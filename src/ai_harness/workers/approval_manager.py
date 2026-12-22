"""Construct only decisions supported by the received protocol request."""
from typing import Any


def approval_choices(method: str, params: dict[str, Any]) -> list[str]:
    if method == 'item/permissions/requestApproval':
        return ['accept', 'acceptForSession', 'decline']
    if method == 'item/fileChange/requestApproval':
        return ['accept', 'acceptForSession', 'decline', 'cancel']
    if method != 'item/commandExecution/requestApproval':
        return []
    if params.get('kind') == 'humanCommand':
        return ['accept', 'decline', 'cancel']
    choices = ['accept', 'acceptForSession', 'decline', 'cancel']
    proposal = params.get('proposedExecpolicyAmendment')
    if isinstance(proposal, list) and proposal and all(isinstance(item, str) for item in proposal):
        choices.append('acceptSimilar')
    network = params.get('proposedNetworkPolicyAmendments')
    if isinstance(network, list):
        for index, item in enumerate(network):
            if isinstance(item, dict) and item.get('action') in ('allow', 'deny') and isinstance(item.get('host'), str) and item['host']:
                choices.append(f'network:{index}')
    return choices


def approval_result(method: str, params: dict[str, Any], decision: str) -> dict[str, Any]:
    if decision not in approval_choices(method, params):
        raise ValueError('Unsupported approval decision')
    if method == 'item/permissions/requestApproval':
        return {'permissions': params['permissions'] if decision != 'decline' else {}, 'scope': 'session' if decision == 'acceptForSession' else 'turn'}
    if decision == 'acceptSimilar':
        return {'decision': {'acceptWithExecpolicyAmendment': {'execpolicy_amendment': params['proposedExecpolicyAmendment']}}}
    if decision.startswith('network:'):
        index = int(decision.split(':', 1)[1])
        return {'decision': {'applyNetworkPolicyAmendment': {'network_policy_amendment': params['proposedNetworkPolicyAmendments'][index]}}}
    return {'decision': decision}
