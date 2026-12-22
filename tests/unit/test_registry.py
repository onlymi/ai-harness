import json
import pytest
from ai_harness.routing.registry import load_registry, available_models


def test_only_enabled_server_confirmed_efforts(tmp_path):
    path = tmp_path / 'models.json'
    row = dict(id='test', display_name='Test', allowed_efforts=['low', 'high'], enabled=True, routing_guidance='')
    path.write_text(json.dumps([row]))
    models = load_registry(path)
    assert available_models(models, {'test': {'medium', 'high'}}) == {'test': {'high'}}
    assert available_models(models, {}) == {}
    models[0].enabled = False
    assert available_models(models, {'test': {'high'}}) == {}


def test_duplicate_models_rejected(tmp_path):
    path = tmp_path / 'models.json'
    row = dict(id='test', display_name='Test', allowed_efforts=['low'], enabled=True, routing_guidance='')
    path.write_text(json.dumps([row, row]))
    with pytest.raises(ValueError):
        load_registry(path)


def test_exact_server_id_mapping_and_effort_intersection():
    from ai_harness.routing.catalog import ServerModel, match_models, routing_models
    from ai_harness.routing.registry import ModelConfig
    candidate = ModelConfig(id='server-id', display_name='Display label', allowed_efforts=['low', 'high'], enabled=True, routing_guidance='')
    remote = ServerModel(id='server-id', model='actual-runtime-id', display_name='Different label', efforts=('high', 'medium'))
    assert match_models([candidate], [remote])['server-id'] == remote
    assert routing_models([candidate], [remote]) == {'actual-runtime-id': {'high'}}
    assert routing_models([candidate], [ServerModel('other', 'other-model', 'Display label', ('high',))]) == {}
    assert routing_models([candidate], [remote, remote]) == {}
