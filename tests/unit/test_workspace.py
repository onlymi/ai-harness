import tempfile
import unittest
from pathlib import Path
from ai_harness.context.manager import collect_context
from ai_harness.workspace.project_config import load_project
from ai_harness.workspace.resolver import resolve_project


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / 'frontend' / 'nested').mkdir(parents=True)
        (self.root / '.harness.toml').write_text('[project]\nname="Example"\n[targets.frontend]\npath="frontend"\n[targets.shared]\npath="."\n')

    def tearDown(self):
        self.tmp.cleanup()

    def test_discovery_and_target(self):
        project, target = resolve_project(self.root / 'frontend' / 'nested')
        self.assertEqual((project.name, target), ('Example', 'frontend'))
        self.assertEqual(resolve_project(self.root)[1], 'auto')

    def test_path_traversal_rejected(self):
        (self.root / '.harness.toml').write_text('[project]\nname="x"\n[targets.bad]\npath=".."\n')
        with self.assertRaises(ValueError):
            load_project(self.root)

    def test_symlink_escape_rejected(self):
        (self.root / 'outside').symlink_to(self.root.parent)
        (self.root / '.harness.toml').write_text('[project]\nname="x"\n[targets.bad]\npath="outside"\n')
        with self.assertRaises(ValueError):
            load_project(self.root)

    def test_context_scoped_and_bounded(self):
        (self.root / 'AGENTS.md').write_text('root')
        (self.root / 'frontend' / 'AGENTS.md').write_text('frontend')
        context = collect_context(load_project(self.root), 'frontend', 7)
        self.assertEqual(context.project_instructions, 'root')
        self.assertEqual(context.target_instructions, (('frontend/AGENTS.md', 'fro'),))
        self.assertEqual(collect_context(load_project(self.root), 'auto').target_instructions, ())

    def test_context_project_isolation_and_manifest_names_only(self):
        other = self.root / 'other'
        other.mkdir()
        (other / 'AGENTS.md').write_text('other secret')
        (self.root / 'frontend' / 'package.json').write_text('{"secret":"never send"}')
        (self.root / '.env').write_text('SECRET=never-send')
        context = collect_context(load_project(self.root), 'frontend')
        self.assertIn('frontend/package.json', context.target_manifests)
        self.assertNotIn('never send', repr(context))
        self.assertNotIn('other secret', repr(context))
        self.assertNotIn('.env', repr(context))

    def test_exclusions_and_utf8_budget(self):
        (self.root / 'AGENTS.md').write_text('가나다')
        (self.root / 'frontend' / 'AGENTS.md').write_text('frontend')
        context = collect_context(load_project(self.root), 'frontend', 4, exclude=('frontend/AGENTS.md',))
        self.assertLessEqual(len(context.project_instructions.encode()), 4)
        self.assertEqual(context.target_instructions, ())

    def test_discover_configured_projects_only(self):
        from ai_harness.workspace.resolver import discover_projects
        workspace = self.root / 'workspace'
        workspace.mkdir()
        project = workspace / 'one'
        project.mkdir()
        (project / '.harness.toml').write_text('[project]\nname="one"\n[targets.shared]\npath="."\n')
        (workspace / 'ignored').mkdir()
        self.assertEqual([p.name for p in discover_projects(workspace)], ['one'])
        self.assertEqual(discover_projects(workspace, harness_root=project), [])

    def test_non_git_ignore_rules_fail_closed_and_symlink_secrets(self):
        (self.root / 'AGENTS.md').write_text('project')
        (self.root / '.gitignore').write_text('AGENTS.md\n')
        self.assertEqual(collect_context(load_project(self.root), 'auto').project_instructions, '')
        (self.root / '.gitignore').unlink()
        (self.root / '.env.secret').write_text('token=secret')
        (self.root / 'AGENTS.md').unlink()
        (self.root / 'AGENTS.md').symlink_to(self.root / '.env.secret')
        self.assertEqual(collect_context(load_project(self.root), 'auto').project_instructions, '')

    def test_load_request_limits_path_and_sensitive_files(self):
        from ai_harness.context.manager import load_request_file
        (self.root / 'request.txt').write_text('do work')
        (self.root / 'credentials.txt').write_text('secret')
        project = load_project(self.root)
        self.assertEqual(load_request_file(project, 'request.txt'), 'do work')
        with self.assertRaises(ValueError):
            load_request_file(project, '../outside')
        with self.assertRaises(ValueError):
            load_request_file(project, 'credentials.txt')
        with self.assertRaises(ValueError):
            load_request_file(project, 'request.txt', max_bytes=2)

    def test_load_request_rejects_credential_content(self):
        from ai_harness.context.manager import load_request_file
        (self.root / 'notes.txt').write_text('api_key = "example-secret"')
        with self.assertRaisesRegex(ValueError, 'credentials'):
            load_request_file(load_project(self.root), 'notes.txt')
