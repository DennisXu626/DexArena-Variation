# Offline extraction of GPU titles from a freshly authenticated Monica page.
[CmdletBinding()]
param([string]$Path = '.local/monica/status.html', [string]$Node = 'lyg0295')
$ErrorActionPreference = 'Stop'
$html = [IO.File]::ReadAllText([IO.Path]::GetFullPath($Path))
$headers = [regex]::Matches($html, '>(lyg\d+)\s*\u00b7\s*Server\s*(\d+)</span>')
$found = @($headers | Where-Object {$_.Groups[1].Value -eq $Node})
if ($found.Count -ne 1) { throw 'Expected one exact node header.' }
$header = $found[0]
$end = $html.Length
foreach ($other in $headers) { if ($other.Index -gt $header.Index) {$end = $other.Index; break} }
$block = $html.Substring($header.Index, $end-$header.Index)
$cards = [regex]::Matches($block, 'title="GPU (\d+)\s*\u00b7\s*Shard (\d+)/(\d+)\s*\u00b7\s*(\d+)/(\d+) MiB"')
if ($cards.Count -ne 8) {throw 'Expected eight GPU occupancy titles; page format may have changed.'}
$rows = foreach ($card in $cards) {
 [PSCustomObject]@{Node=$Node;Gpu=[int]$card.Groups[1].Value;ShardAvailable=[int]$card.Groups[2].Value;ShardTotal=[int]$card.Groups[3].Value;UsedMiB=[int]$card.Groups[4].Value;TotalMiB=[int]$card.Groups[5].Value;FreeMiB=([int]$card.Groups[5].Value-[int]$card.Groups[4].Value);SnapshotFileTime=(Get-Item -LiteralPath $Path).LastWriteTime.ToString('o')}
}
$rows | ConvertTo-Json
