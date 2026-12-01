"""Track observed usage across a two-call Gemini transaction, even if it fails.

Missing usage is unknown, not zero actual billed tokens. No raw provider errors,
headers, requests or response bodies are added to failure telemetry.
"""
from __future__ import annotations
from dataclasses import dataclass
from contextvars import ContextVar
import math
import os
import time

@dataclass
class UsageLedger:
    deadline: float | None = None
    responses: int = 0
    metadata_responses: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    tokens: int = 0
    def observe(self,response):
        self.responses+=1
        m=response.get('usageMetadata') if isinstance(response,dict) else None
        if not isinstance(m,dict) or not any(k in m for k in ('promptTokenCount','candidatesTokenCount','thoughtsTokenCount','totalTokenCount')):return
        self.metadata_responses+=1
        p,c,t=usage(m)
        self.input_tokens+=p;self.output_tokens+=c;self.tokens+=t
    def telemetry(self):
        return {'observed_provider_responses':self.responses,'responses_with_usage':self.metadata_responses,
                'usage_accounting':'observed_metadata_only; failed or missing responses may still incur costs',
                'transaction_budget_enabled':self.deadline is not None}

ACTIVE_LEDGER=ContextVar('parcelpilot_usage_ledger',default=None)

def integer(value):
    try:
        n=float(value)
        return int(n) if math.isfinite(n) and 0<=n<=10**9 and n.is_integer() and not isinstance(value,bool) else 0
    except (ValueError,TypeError,OverflowError):return 0

def usage(m):
    m=m if isinstance(m,dict) else {}
    p=integer(m.get('promptTokenCount'));c=integer(m.get('candidatesTokenCount'))+integer(m.get('thoughtsTokenCount'))
    # total may also include provider overhead; keep observed total if present.
    t=max(p+c,integer(m.get('totalTokenCount')))
    return p,c,t

def observe(response):
    ledger=ACTIVE_LEDGER.get()
    if ledger is not None:ledger.observe(response)

class ProviderFailure(RuntimeError):
    def __init__(self,ledger,error):
        self.ledger=ledger
        # Deliberately do not preserve message: provider/malformed-response
        # exceptions may contain arbitrary text. Exception class is enough.
        self.category=type(error).__name__
        super().__init__('Gemini request or response failed; staff review required.')

def call(implementation,*args,**kwargs):
    ledger=UsageLedger();token=ACTIVE_LEDGER.set(ledger)
    try:
        configured=float(os.environ.get('GEMINI_TRANSACTION_BUDGET_S','0') or '0')
        if not math.isfinite(configured) or configured<0:raise ValueError('Invalid transaction budget')
        if configured:ledger.deadline=time.monotonic()+configured
        result=implementation(*args,**kwargs)
        if result.get('mode')=='gemini_agent':result.update(ledger.telemetry())
        return result
    except (RuntimeError, ValueError, TypeError, AttributeError, KeyError, IndexError, OSError) as exc:
        raise ProviderFailure(ledger,exc) from None
    finally:ACTIVE_LEDGER.reset(token)

def failure_fields(exc,estimate):
    if not isinstance(exc,ProviderFailure):return {'error_type':type(exc).__name__,'error_message':'Gemini request or response failed; staff review required.'}
    ledger=exc.ledger
    try:cost=estimate(ledger.input_tokens,ledger.output_tokens)
    except (ValueError,TypeError,OverflowError):cost=0.0
    return {'error_type':exc.category,'error_message':str(exc),'input_tokens':ledger.input_tokens,'output_tokens':ledger.output_tokens,
            'tokens':ledger.tokens,'cost_eur':cost,**ledger.telemetry()}

def extract(response):
    """Reject non-object/empty/malformed candidates and unsafe finish reasons."""
    if not isinstance(response,dict):raise RuntimeError('Invalid Gemini response shape')
    candidates=response.get('candidates')
    if not isinstance(candidates,list) or not candidates or not isinstance(candidates[0],dict):raise RuntimeError('Gemini returned no candidate')
    candidate=candidates[0]
    if candidate.get('finishReason') not in (None,'STOP'):raise RuntimeError('Gemini candidate did not finish normally')
    content=candidate.get('content')
    if not isinstance(content,dict) or not isinstance(content.get('parts'),list) or not content['parts'] or not all(isinstance(p,dict) for p in content['parts']):raise RuntimeError('Invalid Gemini content shape')
    return content,response.get('usageMetadata') or {}


class TransactionBudgetExceeded(RuntimeError):
    """Cooperative retry/deadline exhaustion, not a hard wall-clock guarantee."""

def remaining_timeout(default):
    ledger=ACTIVE_LEDGER.get()
    if ledger is None or ledger.deadline is None:return default
    remaining=ledger.deadline-time.monotonic()
    if remaining<=0:raise TransactionBudgetExceeded('Transaction budget exhausted')
    return min(default,remaining)

def retry_wait(delay):
    ledger=ACTIVE_LEDGER.get()
    if ledger is not None and ledger.deadline is not None:
        if ledger.deadline-time.monotonic()<=delay:
            raise TransactionBudgetExceeded('Insufficient time remaining for another retry')
    time.sleep(delay)
