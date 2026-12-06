"""Verify Caiyun Weather ad rewrites, MITM host preservation, module files, and workflow wiring."""

from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github/scripts/apply_caiyun_ads.py"
MITM_HOSTS = (
    "ad.caiyunapp.com",
    "biz.cyapi.cn",
    "wrapper.cyapi.cn",
    "starplucker.cyapi.cn",
)
BASE = (
    "[General]\nkeep-setting = true\n"
    "[Rule]\nFINAL,PROXY\n"
    "[URL Rewrite]\n# BEGIN Baidu Netdisk ad overrides\n"
    "^https?://pan\\.baidu\\.com/buy/ad/conf(?:\\?|$) - reject-200\n"
    "# END Baidu Netdisk ad overrides\n"
    "^https?://(www.)?g.cn https://www.google.com 302\n\n"
    "[MITM]\nenable = true\nhostname = *.google.cn, pan.baidu.com, mobads.baidu.com\n"
)


def patched_config(text: str) -> str:
    """Apply apply_caiyun_ads.py to one isolated config and return the result."""
    with tempfile.TemporaryDirectory() as directory:
        config = Path(directory) / "blair_group.conf"
        config.write_text(text, encoding="utf-8")
        result = subprocess.run(
            ["python3", "-B", str(SCRIPT), str(config)],
            capture_output=True, text=True, check=False,
        )
        if result.returncode:
            raise AssertionError(result.stderr)
        return config.read_text(encoding="utf-8")


class CaiyunAdsTests(unittest.TestCase):
    """Verify Caiyun Weather URL rewrites, MITM preservation, and standalone module."""

    def test_rewrites_match_ad_endpoints_without_touching_weather_apis(self):
        """Reject rules must cover Caiyun ad endpoints and spare weather/radar APIs."""
        config = patched_config(BASE)
        section = config.split("[URL Rewrite]\n", 1)[1].split("[MITM]", 1)[0]
        patterns = [
            line.split()[0] for line in section.splitlines()
            if line and not line.startswith("#") and (" - reject" in line)
        ]
        for url in (
            "https://ad.caiyunapp.com/v1/ad",
            "https://biz.cyapi.cn/p/v1/entries?token=abc",
            "https://biz.cyapi.cn/p/v1/trial_card/info",
            "https://starplucker.cyapi.cn/v3/operation/homefeatures?lang=zh",
            "https://starplucker.cyapi.cn/v3/notification/message_center",
            "https://wrapper.cyapi.cn/v1/splash?ver=7",
        ):
            self.assertTrue(any(re.search(pattern, url) for pattern in patterns), url)
        for url in (
            "https://wrapper.cyapi.cn/v2.7/token/116.3,40.0/weather",
            "https://wrapper.cyapi.cn/v1/radar/fine_images",
            "https://wrapper.cyapi.cn/v1/vehicle_limit",
            "https://starplucker.cyapi.cn/v3/lifeindex",
            "https://biz.cyapi.cn/api/v1/certificates",
        ):
            self.assertFalse(any(re.search(pattern, url) for pattern in patterns), url)

    def test_preserves_existing_blocks_and_is_idempotent(self):
        """Applying twice must be idempotent and keep Baidu and MITM settings intact."""
        once = patched_config(BASE)
        self.assertEqual(patched_config(once), once)
        for host in MITM_HOSTS:
            self.assertIn(host, once.split("[MITM]", 1)[1])
        self.assertIn("enable = true", once)
        self.assertIn("# BEGIN Baidu Netdisk ad overrides", once)

    def test_checked_in_configs_module_and_release_workflow(self):
        """Both configs, standalone module/script, and release workflow must stay wired."""
        for name in ("lazy.conf", "blair_group.conf"):
            config = (ROOT / name).read_text(encoding="utf-8")
            self.assertEqual(patched_config(config), config)
            for host in MITM_HOSTS:
                self.assertIn(host, config.split("[MITM]", 1)[1])

        module_text = (ROOT / "modules/caiyun-ad.module").read_text(encoding="utf-8")
        self.assertIn("modules/caiyun-ad.js", module_text)
        self.assertIn("wrapper.cyapi.cn", module_text)
        js_text = (ROOT / "modules/caiyun-ad.js").read_text(encoding="utf-8")
        self.assertIn("/v1/activity", js_text)
        self.assertNotIn("vip_expired_at", js_text)

        workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        cmd = "python3 release/.github/scripts/apply_caiyun_ads.py release/lazy.conf release/blair_group.conf"
        self.assertIn(cmd, workflow)
        self.assertLess(workflow.index("apply_baidu_ads.py"), workflow.index(cmd))
        self.assertLess(workflow.index(cmd), workflow.index("compile_policy.py"))


if __name__ == "__main__":
    unittest.main()
