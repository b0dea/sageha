# Contributing

Contributions are welcome: fixes, reports from machines other than the Oracle Dual Boiler, and
corrections to the README.

## How

1. Fork the repository and make a branch.
2. Make the change, with a test that fails without it.
3. Run the checks:

   ```bash
   pip install -r requirements-test.txt ruff
   pytest -q -p no:cacheprovider --no-cov
   ruff check custom_components tests
   ```

   `ruff` reports some findings that were there before this project. Add none.
4. Open a pull request that says what changed and how you checked it, including which machine
   model and firmware you tried it on, if any.

Only the maintainer can push to this repository. Everyone else contributes through pull
requests, or forks the project under its MIT licence.

## Reporting what works on another model

That is the most useful contribution there is. Download the diagnostics from the machine's
device page in Home Assistant: serial numbers and names are removed from it. Open an issue with
it, the model, and what you tried. Facts about a model live in the
[sagecoffee](https://github.com/b0dea/sagecoffee) library, in `src/sagecoffee/profiles.py`.

A change that needs the library goes into the library first.

## Rules

- **Nothing that identifies you or your machine.** No serial numbers, MAC addresses, pairing
  links or codes, account ids, tokens, e-mail addresses or home network details, in code,
  tests, issues, logs or commit messages. Use placeholders.
- **Nothing from the vendor.** No code, files, images or keys from the vendor's apps or
  firmware. Describe what the service and the machine do, in your own words.
- **Only your own machine and your own account.** Nothing that reaches other people's
  appliances or accounts, guesses codes, or works around a restriction the machine enforces.
- Tests do not reach the network.

By contributing you agree that your contribution is licensed under the MIT licence of this
project.
