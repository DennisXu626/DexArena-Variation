# Clean checkout verification

The delivery verifier ran in three independent checkouts of `ec6c7e42bafd53019ff807f63757a03ae5fbfc1f`. The Windows checkout ran on NTFS in a Microsoft Server 2022 WinPE virtual machine, build 20348.587, with Git for Windows and CPython. Physics and rendering ran on Linux. [Commands and output on each platform](clean-checkouts.json) · [Earlier Windows failure](../before/windows-autocrlf.json) · [Earlier Linux failure](../before/linux-autocrlf.json)

| System | Git | core.autocrlf | Clean after verification | Verifier exit |
| --- | --- | --- | --- | --- |
| Linux-7.0.0-30-generic-x86_64-with-glibc2.39 | git version 2.43.0 | false | True | 0 |
| Linux-7.0.0-30-generic-x86_64-with-glibc2.39 | git version 2.43.0 | true | True | 0 |
| Windows-10-10.0.20348-SP0 | git version 2.56.1.windows.2 | true | True | 0 |

From a directory with writable storage, create a new checkout for each setting. Set `core.autocrlf` before checking out files. On Windows use an NTFS destination and `true`. On Linux repeat the commands with `false` in a second new destination. Install Pillow for the selected Python interpreter.

```sh
git clone --no-checkout https://github.com/DennisXu626/DexArena-Variation.git review
git -C review config core.autocrlf true
git -C review checkout --detach ec6c7e42bafd53019ff807f63757a03ae5fbfc1f
cd review
python -X utf8 docs/variation/position_profiles/verify_delivery.py furniture
git status --porcelain
```

The PR body identifies the subsequent publication commit and its independent clean-checkout rerun.
