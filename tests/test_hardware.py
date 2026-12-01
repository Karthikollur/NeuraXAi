import subprocess
import unittest
from unittest import mock

from engines import hardware


class TestHardware(unittest.TestCase):
    @mock.patch("engines.hardware.psutil.cpu_count", return_value=8)
    @mock.patch("engines.hardware.psutil.virtual_memory")
    @mock.patch("engines.hardware.subprocess.run", side_effect=FileNotFoundError)
    def test_cpu_only_when_nvidia_smi_is_missing(self, _run, memory, _cores):
        memory.return_value.total = 16 * 1024 ** 3
        info = hardware.system_info()
        self.assertEqual(info["accelerator"], "CPU only")
        self.assertEqual(info["gpus"], [])
        self.assertEqual(info["ram_gb"], 16.0)

    @mock.patch("engines.hardware.psutil.cpu_count", return_value=16)
    @mock.patch("engines.hardware.psutil.virtual_memory")
    @mock.patch("engines.hardware.subprocess.run")
    def test_nvidia_vram_is_reported(self, run, memory, _cores):
        memory.return_value.total = 32 * 1024 ** 3
        run.return_value = subprocess.CompletedProcess([], 0, "NVIDIA RTX, 8192\n", "")
        info = hardware.system_info()
        self.assertEqual(info["gpus"], [{"name": "NVIDIA RTX", "vram_gb": 8.0}])
        self.assertEqual(info["accelerator"], "NVIDIA RTX")

    def test_large_models_are_marked_may_be_slow(self):
        models = [{"name": "small", "size_gb": 2}, {"name": "large", "size_gb": 12}]
        hardware_info = {"ram_gb": 8, "gpus": [], "accelerator": "CPU only"}
        rows = hardware.recommend_models(models, hardware_info)
        self.assertEqual([row["may_be_slow"] for row in rows], [False, True])
        self.assertEqual(rows[1]["recommendation"], "may be slow")


if __name__ == "__main__":
    unittest.main()
