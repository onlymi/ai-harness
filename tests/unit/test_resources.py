from ai_harness.config import resources


def test_installed_resource_lookup(monkeypatch, tmp_path):
    installed = tmp_path / 'share' / 'ai-harness'
    (installed / 'config').mkdir(parents=True)
    (installed / 'prompts').mkdir()
    (installed / 'config' / 'settings.toml').write_text('')
    (installed / 'prompts' / 'planner.md').write_text('')
    monkeypatch.setattr(resources, '__file__', str(tmp_path / 'lib' / 'site-packages' / 'ai_harness' / 'config' / 'resources.py'))
    monkeypatch.setattr(resources.sys, 'prefix', str(tmp_path))
    assert resources.resource_root() == installed
    assert not resources.is_checkout(installed)
