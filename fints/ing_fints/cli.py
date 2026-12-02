import argparse
import getpass
import json
import os
import sys
from pathlib import Path
from .adapter import INGAdapter, HumanActionRequired, valid_user_id, valid_product_id
from .credentials import save_credentials, load_credentials, forget_credentials, MissingCredentials
from .diagnostics import explain
from .probe import probe


def setup():
    """Prompt for login and product ID with hidden input and store them in the OS keychain."""
    user_id = getpass.getpass('ING online-banking username (hidden): ')
    pin = getpass.getpass('ING online-banking password (hidden): ')
    product_id = getpass.getpass('FinTS product registration number (hidden): ').strip()
    if not valid_user_id(user_id) or not pin:
        raise ValueError('Invalid credentials')
    if not valid_product_id(product_id):
        raise ValueError('The product registration number must be at most 25 letters and digits')
    save_credentials(user_id, pin, product_id)
    print('Credentials and product ID saved in OS keychain.')


def run_probe(report_path):
    """Run one authorized live probe; return its exit code."""
    adapter = INGAdapter(*load_credentials())
    try:
        with adapter.connect():
            report = probe(adapter, live=True)
    except HumanActionRequired:
        print('Stopped: authentication challenge. Use trusted local banking setup; no retry performed.',
              file=sys.stderr)
        return 2
    except Exception:
        # Never display bank/library exceptions or protocol traces; return codes only.
        print('Stopped: bank session failed. No retry performed; no diagnostic payload was saved.',
              file=sys.stderr)
        print(explain(adapter.return_codes) or 'The bank sent no error code.', file=sys.stderr)
        return 2
    output = json.dumps(report, indent=2) + '\n'
    if report_path:
        # Do not clobber files or follow existing symlinks.
        fd = os.open(report_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as stream:
            stream.write(output)
    print(output, end='')
    return 0 if report['milestone_0_passed'] else 3


def main(argv=None):
    parser = argparse.ArgumentParser(description='Local read-only ING feasibility gate')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('setup', help='Save login and product ID to OS keychain using hidden prompts')
    sub.add_parser('forget', help='Delete locally stored bank credentials')
    live = sub.add_parser('probe', help='Explicitly authorized one-shot live bank reads')
    live.add_argument('--approve-live-read', action='store_true', required=True)
    live.add_argument('--report', type=Path)
    args = parser.parse_args(argv)
    if not sys.stdin.isatty():
        parser.error('Run from a trusted interactive terminal')
    try:
        if args.command == 'setup':
            setup()
            return 0
        if args.command == 'forget':
            forget_credentials()
            print('Credentials removed.')
            return 0
        return run_probe(args.report)
    except MissingCredentials as error:
        print(str(error), file=sys.stderr)
    except Exception:
        print('Stopped: local setup, dependency or report failure. No bank contact was retried.',
              file=sys.stderr)
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
