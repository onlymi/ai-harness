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
