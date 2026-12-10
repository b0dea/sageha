# Credits and origins

`b0dea/sageha` began as a copy of
[simonjgreen/sageha](https://github.com/simonjgreen/sageha), Simon Green's Home Assistant
integration for Sage/Breville Wi-Fi coffee machines, and is built on it. It gathers work by
several people that was tested but never merged there, adds its own, and runs on the
[b0dea/sagecoffee](https://github.com/b0dea/sagecoffee) library. The people are named in the
[README](README.md#credits); this page says which part came from where.

## What this project adds to the original

| Change | Where it came from |
|---|---|
| Two-step login (MFA), wake schedules that keep the ones made in the app, single-boiler machines, fault names, Wi-Fi signal sensor | [simonjgreen/sageha#66](https://github.com/simonjgreen/sageha/pull/66) by claesmathias |
| The state stream restarts after a failure, entities go unavailable while it is down, and a repair issue appears if it stays down | claesmathias |
| Power switch that does not flip back while the cloud catches up; optional warm-up Live Activity for the iOS companion app | claesmathias |
| Low Water problem sensor | [simonjgreen/sageha#62](https://github.com/simonjgreen/sageha/pull/62) by ITSpecialist111 |
| Oracle Jet: sensors only, no controls, since the machine ignores commands | idea from [simonjgreen/sageha#65](https://github.com/simonjgreen/sageha/pull/65) by borsic77; the model list lives in the library |
| Faults shown by name or code. The merged fault sensor and fault attribute each expected a different payload shape; both now read the library's parsed list | this project |
| Diagnostics download with the last reported state and the newest raw messages, serial numbers and names removed | this project |
| Turning the Power switch on fails with an explanation when the machine reports remote power-on off, where it used to report success and do nothing | this project |
| Phone notifications for machine events (ready, switched on or off, water low, fault) through any Home Assistant notifier, and a Machine event entity that fires the same events | this project; the events are the four the vendor app pushes, plus faults |
| Warm-up progress, a "ready at" estimate and the length of the last warm-up | this project |
| Auto-off time and screen temperature unit as selects; a Remove wake schedule action; a firmware update status sensor | this project; see the library's [docs/api.md](https://github.com/b0dea/sagecoffee/blob/main/docs/api.md) |
| Repair issues when the machine's region switches remote power-on off, and when its clock is in another time zone than Home Assistant's | this project; both seen on a BES995 |
| Automation blueprints: ready by a set time, ready when the phone alarm rings, off when nobody is home | this project |
| A setting no longer flips back to its old value for a moment after being changed (work light, brightness, volume, theme): the value the cloud is still delivering is shown | this project; seen on a BES995 |
| Notification tags no longer contain the machine's serial number, which travelled through the push services | this project |

The table is kept up to date as things are added.

## Pairing

The machine must be paired with a Sage/Breville account before this integration can see it. The
vendor app does that, and it is not offered in every country. The library can do it without
the app: see
[docs/pairing.md](https://github.com/b0dea/sagecoffee/blob/main/docs/pairing.md).

On an Oracle Dual Boiler the region chosen on the machine decides whether it accepts a remote
power-on. In a region where the vendor app is not offered it stays linked and can be switched
off, but ignores "on"; the same guide has the details.

## Installing

In HACS: the three-dot menu → Custom repositories → `https://github.com/b0dea/sageha`, type
Integration. Then download "Sage Coffee" and restart Home Assistant. If the original's version
is already installed, remove it in HACS first; the configured integration and its entities stay.

## Relation to the original

This is its own project. It does not open pull requests on the original, and its git history
starts with this project: the original's history is at the address above. Its changes are
MIT-licensed like the original, and anyone, the original's author included, is welcome to take
them. Fixes made in the original later are brought in by hand, with credit here.

## Releasing

- A change that needs the library goes into `b0dea/sagecoffee` first, gets a tag there, and the
  requirement in `manifest.json` and `requirements-test.txt` is moved to that tag's commit.
