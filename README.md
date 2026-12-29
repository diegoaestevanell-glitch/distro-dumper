# Distro Dumper

Overengineered Python script and Docker container to automatically dump Linux/BSD torrents from
various sources.


## Usage

Choose which modules to run with `DUMPER_MODULES`, then set the required variables for each
one. This example checks for the latest Arch release and current Debian CD images for
amd64 and arm64.

```dotenv
DUMPER_MODULES=arch,debian
DEBIAN_ARCHS=amd64,arm64
DEBIAN_MEDIA=cd
```

Separate multiple values with commas. Switches accept `true` or `false` in any combination of
uppercase and lowercase letters.
A ✓ marks a required variable. In the module tables, it applies only when you select that module.
If a selected module rejects its settings, Distro Dumper logs the error and exits with status 1
before checking any releases.

| Variable | Required | Default | Description |
| --- | :---: | --- | --- |
| `DUMPER_MODULES` | ✓ | — | Choose one or more of `arch`, `debian`, `manjaro`, `raspberry_pi_os` and `cachyos`. The `example` module returns no torrents. |
| `DUMPER_INTERVAL` | | `3600` | Seconds to wait between runs. Use a positive integer. |
| `DUMPER_DIRECTORY` | | `/dump` | Where to copy new torrent files. You can point your torrent client at this directory. |
| `DUMPER_CACHE` | | `/cache` | Where to keep downloaded torrent files. Distro Dumper skips filenames already in the cache. |
| `DUMPER_DEBUG` | | `false` | Set to `true` to enable debug logging. |

The Docker image creates both directories. If you run the script directly or change the paths,
make sure both directories exist and the user running Distro Dumper can write to them.


## Modules

The module names below match the keys in `__AVAILABLE_MODULES` in
[`distrodumper/config_helper.py`](distrodumper/config_helper.py). Add new modules there.


### Arch

| Variable | Required | Default | Description |
| --- | :---: | --- | --- |
| `ARCH_GET_ALL` | | `false` | By default, only the latest release is selected. Set to `true` to get all releases on the [Arch release page](https://archlinux.org/releng/releases/). |
| `ARCH_GET_AVAILABLE` | | `false` | Reserved for filtering releases by webseed availability. Setting it logs a warning and has no effect on downloads. |


### Debian

The `debian` module checks the current release. Debian may not publish every combination of
architecture, media type and flavor.

| Variable | Required | Default | Description |
| --- | :---: | --- | --- |
| `DEBIAN_ARCHS` | ✓ | — | Architectures to check. Accepted values are `amd64`, `arm64`, `armel`, `armhf`, `i386`, `mips64el`, `mipsel`, `ppc64el` and `s390x`. |
| `DEBIAN_MEDIA` | ✓ | — | Choose `cd`, `dvd` or both. |
| `DEBIAN_EXTRA_FLAVORS` | | No extras | Add `edu`, `mac` or both. The standard flavor is always included. |


### Manjaro

| Variable | Required | Default | Description |
| --- | :---: | --- | --- |
| `MANJARO_FLAVORS` | ✓ | — | Choose from `kde`, `xfce`, `gnome`, `budgie`, `cinnamon`, `i3` and `mate`. ARM, Sway and Docker images are unsupported. |


### Raspberry Pi OS

Use `raspberry_pi_os` in `DUMPER_MODULES`. The module does not support `oldstable` releases.

| Variable | Required | Default | Description |
| --- | :---: | --- | --- |
| `RPIOS_IMAGES` | ✓ | — | Choose from `raspios_armhf`, `raspios_full_armhf`, `raspios_lite_armhf`, `raspios_arm64`, `raspios_lite_arm64` and `rpd_x86`. |


### CachyOS

| Variable | Required | Default | Description |
| --- | :---: | --- | --- |
| `CACHYOS_EDITIONS` | ✓ | — | Choose `desktop`, `handheld` or both. |


## Development

I've only tested with Python 3.9, but some earlier and all later versions should work as well.

- Create a virtual environment: `$ python3 -m virtualenv venv`.
- Activate the environment: `$ source venv/bin/activate`.
- Install dependencies: `$ pip install -r requirements-dev.txt`.
- Go ham. :)

### Testing & Linting

Testing and linting is done through `tox` environments, make sure you have tox installed and run any
of the environments:

- `tox -e py311` - Runs the package tests with Python 3.11.
- `tox -e py312` - Runs the package tests with Python 3.12.
- `tox -e py313` - Runs the package tests with Python 3.13.
- `tox -e lint` - Runs pylint and outputs the result.
- `tox -e cov` - Runs the package tests with the code coverage analysis.

### Dependency pinning

Dependencies are pinned with `pip-tools`. So any changes should be done via the `.in` files, and
calling `pip-compile`.
