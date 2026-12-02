"""Explain FinTS bank return codes without exposing any bank-provided text."""

LOGIN_REJECTED = ('login rejected: check username, password and a successful ING website '
                  'log-in within the last 90 days before trying again')
KNOWN_CODES = {
    '9078': 'product registration not recognised: ING has not yet activated this FinTS '
            'product ID; wait a week before trying again',
    '9942': LOGIN_REJECTED,
    '9931': LOGIN_REJECTED,
    '9930': LOGIN_REJECTED,
    '9910': LOGIN_REJECTED,
    '9340': LOGIN_REJECTED,
    '3938': 'login locked: unlock it on ing.de',
    '9010': 'bank code or server address rejected',
}


def explain(codes):
    """Return one line listing the bank's 9xxx/3938 codes with known meanings, or None."""
    relevant = [code for code in codes if code.startswith('9') or code == '3938']
    if not relevant:
        return None
    parts = [f"{code} ({KNOWN_CODES[code]})" if code in KNOWN_CODES else code for code in relevant]
    return 'Bank return codes: ' + '; '.join(parts)
