# ING over direct FinTS

Talks to ING's FinTS server (`https://fints.ing.de/fints/`, BLZ `50010517`) directly with [python-fints](https://python-fints.readthedocs.io/), without a banking application in between. FinTS access requires a registered product ID from the Deutsche Kreditwirtschaft ([registration](https://www.fints.org/de/hersteller/produktregistrierung)); never reuse another application's ID.

## Status

The live probe **passed on 2 December 2026**: 12 accounts (9 cash, 3 depots), every cash balance, 836 booked transactions over 90 days, and 38 holdings across the Direkt-Depot and both Smart-Depots, each with ISIN, quantity, price, market value and currency. Values have not yet been reconciled against ING's website. The DK hands new product IDs to banks weekly and each bank activates them on its own schedule, so another bank could still answer `9078` (product not registered) for days or weeks. Implemented and covered by offline tests: OS-keychain credential setup, a restricted read-only ING adapter, account discovery (including depots, which have no IBAN), holdings, balance and transaction reads, exact-decimal MT535 parsing, a redacted feasibility probe, and a stdio MCP server.

ING's FinTS help page lists only Girokonto, Extra-Konto and Direkt-Depot, but in practice both Smart-Depots also return full holdings. Each Smart-Depot has a cash settlement account that ING names "Smart-Konto"; these are reported as kind `settlement` and included in cash balances. Known gap: MT535 valuation dates are missing for most positions.

## Setup

Python 3.12+ and `uv` are required. From this directory, in your own trusted terminal:

```sh
uv sync --locked
uv run ing-fints setup
```

`setup` asks for your ING online-banking **username** (not the old 10-digit access number), password and the FinTS product registration number. The registration terms forbid publishing the product ID, so it lives only in the keychain: never commit it, pass it as an argument or put it in MCP client configuration. Credentials are entered through hidden prompts and stored as one OS-keychain entry. Never paste credentials into chat, command arguments, `.env`, reports or source files. macOS and Windows native keyring backends are allowed; other backends fail closed.

## Explicitly authorized live probe

Running this yourself grants permission for one session of account discovery, holdings, balances and booked transactions. It cannot initiate payments or orders. Use a fresh report filename.

```sh
mkdir -p reports
uv run ing-fints probe --approve-live-read --report reports/feasibility.json
```

Exit codes: `0` gate passed; `3` probe succeeded with insufficient coverage; `2` setup, dependency, authentication, protocol or report failure. Failed calls are never retried automatically, which matters because ING locks the login after three failed attempts. Authentication challenges stop the session without displaying challenge payloads or saving sessions.

On failure the probe prints the bank's four-digit return codes, never bank text. python-fints reports every login-time 9xxx code as a wrong PIN, so the codes are what tell the cases apart: `9078` means ING has not activated the product ID yet (wait a week), while `9942` and similar mean the login itself was rejected. Each rejected login counts towards ING's three-attempt lockout.

The gate requires a recognized Direkt-Depot, Girokonto and Extra-Konto, at least one holding with ISIN, quantity, value and currency, a valid balance and a booked transaction. Reports contain generic labels and masked IBAN suffixes only; they omit amounts, ISINs, account names, counterparties, descriptions and raw protocol responses. Reconcile quantities and values against ING's website yourself.

## MCP server

```sh
./run.sh --enable-transactions
```

Register it with an MCP client, for example:

```sh
codex mcp add ing-fints -- /Users/daniel/code/dankelleher/ing-investment-mcp/fints/run.sh --enable-transactions
```

Tools match the MoneyMoney route: `list_accounts`, `list_holdings`, `get_balances`, `get_portfolio_summary`, `get_sync_status`, and `search_transactions` when started with `--enable-transactions`. Responses use decimal strings, masked account numbers and hashed account IDs; counterparties are withheld and bank text is treated as untrusted data.

Unlike MoneyMoney, this server contacts the bank itself. The first tool call opens one FinTS session that reads all accounts, balances and holdings; that snapshot is cached for 15 minutes. Transaction searches open their own session. **Any failed session pauses all bank contact until the server is restarted**, and the previous snapshot is served as degraded. The pause message includes the bank's return codes. That stops an agent from repeating calls into ING's three-failure lockout. Check the login with the probe before restarting.

ING requires a successful website or QR log-in within the last 90 days for FinTS to work.

## Offline tests

```sh
uv run python -m unittest discover -s tests -v
```

Tests use synthetic in-memory bank records, never real credentials.

See [limitations](LIMITATIONS.md) and [operations and threat model](OPERATIONS.md).
