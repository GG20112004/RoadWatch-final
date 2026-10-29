from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch

from edge.dashboard_process import is_roadwatch,inspect_port


class DashboardProcessTests(unittest.TestCase):
    def test_tcp_table_runtime_error_does_not_crash_or_stop_an_unknown_listener(self):
        with patch('edge.dashboard_process.psutil.net_connections',side_effect=RuntimeError('GetExtendedTcpTable failed')), \
             patch('edge.dashboard_process.socket.socket') as socket, \
             patch('edge.dashboard_process.psutil.Process') as process:
            socket.return_value.__enter__.return_value.bind.side_effect=OSError('occupied')
            self.assertEqual(inspect_port(8501,restart=True),{'occupied':True,'roadwatch':False,'restarted':False})
            process.assert_not_called()

    def test_tcp_table_failure_still_allows_a_free_port_to_be_used(self):
        with patch('edge.dashboard_process.psutil.net_connections',side_effect=RuntimeError('GetExtendedTcpTable failed')), \
             patch('edge.dashboard_process.socket.socket'), \
             patch('edge.dashboard_process.psutil.Process') as process:
            self.assertEqual(inspect_port(8502),{'occupied':False,'roadwatch':False,'restarted':False})
            process.assert_not_called()

    def test_ownership_requires_project_directory_and_exact_app(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            process = Mock()
            process.cwd.return_value = str(root)
            process.cmdline.return_value = ['python.exe','-m','streamlit','run','dashboard/app.py']
            self.assertTrue(is_roadwatch(process,root))
            process.cmdline.return_value[-1] = 'other/app.py'
            self.assertFalse(is_roadwatch(process,root))
            process.cmdline.return_value = ['python.exe','-m','streamlit','run','dashboard/app.py']
            process.cwd.return_value = str(root/'another-project')
            self.assertFalse(is_roadwatch(process,root))
            process.cwd.return_value = str(root)
            process.cmdline.return_value = ['node.exe','scripts/server.mjs','8545']
            self.assertFalse(is_roadwatch(process,root))
