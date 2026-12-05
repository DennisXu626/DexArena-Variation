# Monica automatic occupancy lookup

Credentials were initialized and authenticated successfully on 2026-12-05.
Do not ask the user for screenshots or login again during routine cluster work.

1. Fetch a fresh snapshot with the cached Windows credential (run outside the
   sandbox if LOCALAPPDATA is redirected there):
   `powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/monica/Get-MonicaStatus.ps1 -OutputPath .local/monica/status.html`
2. Extract the submit node's cards:
   `powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/monica/Read-MonicaOccupancy.ps1 -Node lyg0295`
3. Choose sufficient FreeMiB and ShardAvailable > 0, then use pair-slurm.
   Fetch just before submission; stale snapshots do not guarantee availability.

The credential is DPAPI-encrypted for the current Windows user in
`%LOCALAPPDATA%/Codex/Monica/credential.xml`. Never print/decrypt it into output,
copy it to the server, or add it to Git. Local HTML is ignored by Git.
Only request re-initialization on an actual missing credential/authentication
failure; network errors should be retried without requesting a new password.
The initializer accepts console username/hidden password input; no popup.

A parser format failure is not proof of resource availability: inspect the fresh
HTML's node and GPU title attributes and repair the parser before submitting.
