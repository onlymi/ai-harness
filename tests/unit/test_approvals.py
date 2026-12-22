import pytest
from ai_harness.workers.approval_manager import approval_choices, approval_result


def test_approval_choices_only_follow_server_proposals():
    method = 'item/commandExecution/requestApproval'
    params = {'proposedExecpolicyAmendment': ['git', 'status'], 'proposedNetworkPolicyAmendments': [{'action': 'deny', 'host': 'example.invalid'}]}
    assert 'acceptSimilar' in approval_choices(method, params)
    assert approval_result(method, params, 'acceptSimilar') == {'decision': {'acceptWithExecpolicyAmendment': {'execpolicy_amendment': ['git', 'status']}}}
    assert approval_result(method, params, 'network:0') == {'decision': {'applyNetworkPolicyAmendment': {'network_policy_amendment': {'action': 'deny', 'host': 'example.invalid'}}}}
    with pytest.raises(ValueError):
        approval_result(method, {}, 'acceptSimilar')
    assert 'acceptForSession' not in approval_choices(method, {'kind': 'humanCommand'})


def test_permission_session_grants_only_requested_scope():
    method = 'item/permissions/requestApproval'
    params = {'permissions': {'network': {'enabled': True}}}
    assert approval_result(method, params, 'acceptForSession') == {'permissions': params['permissions'], 'scope': 'session'}
    assert approval_result(method, params, 'decline') == {'permissions': {}, 'scope': 'turn'}
