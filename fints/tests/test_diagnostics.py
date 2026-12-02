from types import SimpleNamespace as NS, ModuleType
from unittest import TestCase, main
from unittest.mock import patch
import io
import sys

from ing_fints.adapter import INGAdapter, valid_product_id
from ing_fints.cli import main as cli_main
from ing_fints.diagnostics import explain
from ing_fints.service import FinTSService, ServiceError


def adapter_with_responses(*responses):
    """Build an INGAdapter on a fake python-fints client that replays responses on login."""
    calls = []

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.connection = NS(session=NS(trust_env=True, post=lambda *a, **kw: None))
            self.init_tan_response = None

        def _process_response(self, dialog, segment, response):
            calls.append(response)

        def __enter__(self):
            for response in responses:
                self._process_response(None, None, response)
            raise RuntimeError('Error during dialog initialization, PIN wrong? secret bank text')

        def __exit__(self, *exc):
            return False

    client = ModuleType('fints.client')
    client.NeedRetryResponse = type('Challenge', (), {})
    client.FinTS3PinTanClient = FakeClient
    models = ModuleType('fints.models')
    models.SEPAAccount = NS
    package = ModuleType('fints')
    package.client = client
    with patch.dict(sys.modules, {'fints': package, 'fints.client': client, 'fints.models': models}):
        return INGAdapter('example.user', 'fake-pin', 'FAKEPRODUCT0001'), calls


class DiagnosticsTests(TestCase):
    def test_product_id_limits(self):
        self.assertTrue(valid_product_id('A' * 25))
        for bad in ('', 'A' * 26, 'has-hyphen', 'has space'):
            self.assertFalse(valid_product_id(bad))

    def test_explain_distinguishes_registration_from_login(self):
        self.assertIn('product registration not recognised', explain(['0020', '9078']))
        self.assertIn('login rejected', explain(['9800', '9942']))
        self.assertIn('9800', explain(['9800', '9942']))
        self.assertIsNone(explain(['0020', '3060']))

    def test_adapter_records_codes_but_not_text(self):
        adapter, calls = adapter_with_responses(NS(code='9800', text='secret'), NS(code='9078', text='secret'),
                                                NS(code='9078', text='again'))
        with self.assertRaises(RuntimeError):
            with adapter.connect():
                pass
        self.assertEqual(adapter.return_codes, ['9800', '9078'])
        self.assertEqual(len(calls), 3)

    def test_probe_failure_prints_codes_only(self):
        adapter, _ = adapter_with_responses(NS(code='9078', text='secret bank text'))
        stderr = io.StringIO()
        with patch('ing_fints.cli.INGAdapter', lambda *a: adapter), \
                patch('ing_fints.cli.load_credentials', lambda: ('u', 'p', 'X')), \
                patch('sys.stdin', NS(isatty=lambda: True)), patch('sys.stderr', stderr):
            self.assertEqual(cli_main(['probe', '--approve-live-read']), 2)
        output = stderr.getvalue()
        self.assertIn('9078 (product registration not recognised', output)
        self.assertNotIn('secret', output)

    def test_paused_service_reports_codes(self):
        adapter, _ = adapter_with_responses(NS(code='9942', text='secret'))
        service = FinTSService(lambda: adapter)
        with self.assertRaises(ServiceError) as raised:
            service.accounts()
        self.assertIn('9942 (login rejected', str(raised.exception))
        self.assertNotIn('secret', str(raised.exception))


if __name__ == '__main__':
    main()
