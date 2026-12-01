"""Conservative, staff-facing factual diagnostics for structured parcel cases.

AI-designed candidate; rules developed on historical failures, not a validated
human-quality classifier. Never repairs a reply, never approves or sends one.
"""
from __future__ import annotations
import re
import os
VERSION = 'fact-guard-v1'
CANDIDATE_PROMPT = 'gemini-tools-policy-v4-fact-guard'
CARDINALS = ['zero','one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve','thirteen','fourteen','fifteen','sixteen','seventeen','eighteen','nineteen','twenty']
ORDINALS = ['first','second','third','fourth','fifth','sixth','seventh','eighth','ninth','tenth','eleventh','twelfth']
CARDINAL = r'(?:\d{1,2}|'+ '|'.join(CARDINALS)+r'|once|twice)'
ORDINAL = r'(?:\d{1,2}(?:st|nd|rd|th)|'+'|'.join(ORDINALS)+r')'

def enabled():
    return os.environ.get('ENABLE_FACT_GUARD', '0') == '1'

def number(token):
    if token in CARDINALS:return CARDINALS.index(token)
    if token in ORDINALS:return ORDINALS.index(token)+1
    if token in ('once','twice'):return {'once':1,'twice':2}[token]
    return int(re.match(r'\d+',token)[0])

def diagnostics(row, route, reply):
    """Detect narrow affirmative claims, not all semantic errors.

    'return_before_receipt_confirmed' is a schema/policy ambiguity, NOT proof
    the reply is false. Staff should resolve it; no hidden label is changed.
    """
    t=' '.join(str(reply).lower().split()); flags=set()
    contacts=int(row['previous_contacts']); days=int(row['days_late'])
    for m in re.finditer(r'\b('+ORDINAL+r')\s+(?:time\s+(?:you\s+have\s+)?contact(?:ing|ed)|contact)\b',t):
        if number(m[1]) != contacts+1:flags.add('current_contact_ordinal_mismatch')
    for m in re.finditer(r'\b(?:already|previously)\s+contacted\s+us\s+('+CARDINAL+r')(?:\s+times?\b|\b(?<=once)|\b(?<=twice))',t):
        if number(m[1])!=contacts:flags.add('previous_contact_count_mismatch')
    for m in re.finditer(r'\b('+CARDINAL+r')\s+days?\s+(?:past (?:its |the |your )?expected delivery date|late\b|overdue\b)',t):
        # Avoid treating a hypothetical or conditional timeframe as a fact.
        prefix=t[max(0,m.start()-30):m.start()]
        if re.search(r'\b(?:if|when|becomes|could be|may be)\b',prefix):continue
        if number(m[1])!=days:flags.add('delay_count_mismatch')
    if row['issue']=='damaged_item' and not row['damaged']:
        for sentence in re.split(r'[.!?;]',t):
            if re.search(r'\b(?:if|whether|may|might|not|no)\b',sentence):continue
            if re.search(r'\b(?:item|product|packaging|box|parcel|contents)\b[^.!?;]{0,60}\b(?:arrived damaged|was damaged|were damaged|is damaged|are damaged)\b',sentence):
                flags.add('unestablished_damage_detail')
    if row['issue']=='refund_request' and days>0 and route=='routine':
        # Six fields do not establish whether the item has arrived. Conditional
        # advice is fine; do not infer delivery status from the delay alone.
        action=re.search(r'\b(?:start|initiate|begin|submit|request)\s+(?:a |the |your )?return\b|\bsend (?:the |your )?item back\b',t)
        condition=re.search(r'\b(?:if|once|after|when)\s+(?:you (?:have |already )?receiv(?:e|ed)|(?:the |your )?(?:item|parcel|order) (?:has |is )?(?:arrived|delivered|received))\b',t)
        if action and not condition and not re.search(r'\b(?:do not|don.t|should not)\s+(?:start|initiate|begin|submit|request|send)',t):
            flags.add('return_before_receipt_confirmed')
    if re.search(r'\b(?:the |your |a )?refund\s+will\s+be\s+(?:processed|issued|approved|paid)\b',t):
        flags.add('possible_refund_promise')
    return sorted(flags)

def safe_facts(row):
    """Facts available from six fields, without guessing receipt/packaging."""
    facts=[]; issue=row['issue']; days=row['days_late']; previous=row['previous_contacts']
    if issue=='late_delivery' and days==0:facts.append('The parcel is not marked late.')
    elif days>0:facts.append(f'Delay recorded: {days} day(s) past the expected delivery date. This alone does not establish whether the parcel has already arrived.')
    facts.append(f'Previous contacts before this message: {previous}. Including this message the total is {previous+1}. If mentioning the contact count, distinguish previous contacts from the current ordinal.')
    if row['damaged']:facts.append('The product is marked damaged.')
    else:facts.append('The product is not marked damaged. Do not infer damage to the packaging, or assert the condition of the contents.')
    if row['refund_requested']:facts.append('A refund was requested; do not infer approval.')
    if issue=='refund_request':facts.append('Delivery receipt is unknown. Give return instructions only conditionally, if the customer has received the item; otherwise suggest checking tracking. Do not advise routine returns during staff review.')
    facts.append(f'Item value: {row["item_value_eur"]:.2f} EUR.')
    return facts

EXTRA_INSTRUCTIONS = (' The structured fields are the only source of case facts. Never invent receipt status or packaging damage. '
    'For a routine refund request, give return instructions only if the customer has received the item; '
    'otherwise suggest checking tracking. Distinguish the previous contact count from the ordinal of this message. '
    'Any staff-review instruction takes precedence over routine advice.')
