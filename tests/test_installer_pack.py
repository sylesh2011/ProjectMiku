"""Project Miku: what the Windows installer may carry (installer/pack.py). No keys, memories or settings of this PC."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer"))
import pack  # noqa: E402

KEY = "nvapi-" + "a1B2" * 10


class PackTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "miku"
        self.out = Path(tmp.name) / "stage"
        for rel, text in {
            "settings.example.json": '{"language": "", "avatar_model": ""}',
            "settings.json": '{"avatar_model": "Miku", "services": {"eyes": {"command": ["ssh", "me@mac.local"]}}}',
            ".env.example": "NVIDIA_API_KEY=\nMIKU_LLM_MODEL=\n",
            "brain/.env": f"NVIDIA_API_KEY={KEY}\nMIKU_LLM_MODEL=vendor/model\n",
            "brain/memories/conversations.json": "{}",
            "config/openai_compat.json": "{}",
            "launch.py": "print('hi')",
            "envs/brain/pyvenv.cfg": "home = C:\\Users\\someone\\Python",
            "envs/brain/Lib/site.py": "x = 1",
            "envs/brain/Lib/__pycache__/site.pyc": "x",
            "vendor/tts-engine/cache/tts_infer.yaml": "path: D:\\here",
            "vendor/tts-engine/.openamika-verified.json": "{}",
            "avatar/models/Miku/banks.json": "{}",
        }.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(text, encoding="utf-8")
        self.files = pack.collect(self.root, ["launch.py", ".env.example", "settings.example.json"])

    def test_only_the_listed_things_go_in(self):
        self.assertEqual(self.files, [".env.example", "avatar/models/Miku/banks.json", "envs/brain/Lib/site.py",
                                      "launch.py", "settings.example.json"])

    def test_the_stage_gets_fresh_settings_and_no_key(self):
        pack.stage(self.root, self.out, self.files)
        settings = json.loads((self.out / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(settings, {"language": "en", "avatar_model": "Miku"})
        env = (self.out / "brain/.env").read_text(encoding="utf-8")
        self.assertIn("MIKU_LLM_MODEL=vendor/model", env)
        self.assertNotIn(KEY, env)
        self.assertNotIn("someone", (self.out / "envs/brain/pyvenv.cfg").read_text(encoding="utf-8"))
        # copies, never hard links: her voice engine refuses a file that has a second name
        self.assertEqual((self.root / "launch.py").stat().st_nlink, 1)
        # the originals are as they were
        self.assertIn(KEY, (self.root / "brain/.env").read_text(encoding="utf-8"))
        self.assertIn("someone", (self.root / "envs/brain/pyvenv.cfg").read_text(encoding="utf-8"))
        pack.stage(self.root, self.out, self.files)                       # a second run replaces its own folder
        self.assertTrue((self.out / "launch.py").is_file())

    def test_a_folder_it_did_not_make_is_never_deleted(self):
        self.out.mkdir()
        (self.out / "holiday.jpg").write_text("x")
        with self.assertRaises(SystemExit):
            pack.stage(self.root, self.out, self.files)
        self.assertTrue((self.out / "holiday.jpg").is_file())

    def test_a_key_or_a_private_address_in_a_packed_file_is_found(self):
        secrets = pack.secrets_of(self.root)
        self.assertIn(KEY, secrets)
        self.assertIn("me@mac.local", secrets)
        (self.root / "envs/brain/Lib/oops.txt").write_text(f"token {KEY}", encoding="utf-8")
        (self.root / "envs/brain/Lib/other.txt").write_text("nvapi-" + "z" * 30, encoding="utf-8")
        files = pack.collect(self.root, ["launch.py"])
        self.assertEqual(pack.scan(self.root, files, secrets), ["envs/brain/Lib/oops.txt", "envs/brain/Lib/other.txt"])


if __name__ == "__main__":
    unittest.main()
