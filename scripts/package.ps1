[CmdletBinding()]
param(
	[string]$OutputDirectory
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $root 'dist' }
$version = (Get-Content -LiteralPath (Join-Path $root 'VERSION') -Raw).Trim()
if ($version -notmatch '^\d+\.\d+(\.\d+)?$') { throw 'VERSION must contain a numeric release version.' }
$commit = & git -C $root rev-parse HEAD
if ($LASTEXITCODE -ne 0) { throw 'Cannot determine the Git commit.' }
$status = & git -C $root status --porcelain --untracked-files=normal
if ($LASTEXITCODE -ne 0) { throw 'Cannot determine the working-tree status.' }
$dirty = [bool]$status
if ($dirty) { Write-Warning 'Packaging uncommitted changes. Commit before building a release package.' }

$files = [ordered]@{
	'WebTableViewer.py' = 'jobs\WebTableViewer.py'
	'static/app.js' = 'jobs\static\app.js'
	'static/deadline.js' = 'jobs\static\deadline.js'
	'static/priority.js' = 'jobs\static\priority.js'
	'static/style.css' = 'jobs\static\style.css'
	'templates/index.html' = 'jobs\templates\index.html'
	'templates/priority.html' = 'jobs\templates\priority.html'
	'templates/workflow_columns.html' = 'jobs\templates\workflow_columns.html'
	'requirements.txt' = 'requirements.txt'
	'README.md' = 'README.md'
	'docs/USER-GUIDE.md' = 'docs\USER-GUIDE.md'
	'docs/ARCHITECTURE.md' = 'docs\ARCHITECTURE.md'
	'docs/DATABASE.md' = 'docs\DATABASE.md'
	'docs/TROUBLESHOOTING.md' = 'docs\TROUBLESHOOTING.md'
	'docs/CHANGELOG.md' = 'docs\CHANGELOG.md'
	'docs/TESTING.md' = 'docs\TESTING.md'
	'docs/RELEASE.md' = 'docs\RELEASE.md'
	'docs/DEPLOYMENT.md' = 'docs\DEPLOYMENT.md'
	'docs/HISTORICAL-SETUP.md' = 'docs\HISTORICAL-SETUP.md'
	'docs/images/active.png' = 'docs\images\active.png'
	'docs/images/priority.png' = 'docs\images\priority.png'
	'docs/images/invoicing.png' = 'docs\images\invoicing.png'
	'docs/images/notes.png' = 'docs\images\notes.png'
	'docs/images/diagram.svg' = 'docs\images\diagram.svg'
	'docs/images/database_diagram.svg' = 'docs\images\database_diagram.svg'
	'VERSION' = 'VERSION'
	'iis-example/web.config' = 'jobs\web.config'
}
$hashes = [ordered]@{}
foreach ($entry in $files.GetEnumerator()) {
	$source = Join-Path $root $entry.Value
	if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
		throw "Required deployment file missing: $($entry.Value)"
	}
	$hashes[$entry.Key] = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
}
$builtAt = [DateTime]::UtcNow
$manifest = [ordered]@{
	version = $version
	commit = $commit.Trim()
	workingTreeDirty = $dirty
	builtAtUtc = $builtAt.ToString('o')
	files = $hashes
} | ConvertTo-Json -Depth 4

New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$output = (Resolve-Path $OutputDirectory).Path
$suffix = if ($dirty) { '-dirty' } else { '' }
$name = 'ActiveJobsTracker-{0}{1}.zip' -f $version, $suffix
$archivePath = Join-Path $output $name
Add-Type -AssemblyName System.IO.Compression
$stream = [System.IO.File]::Open($archivePath, [System.IO.FileMode]::CreateNew)
try {
	$archive = New-Object System.IO.Compression.ZipArchive($stream, [System.IO.Compression.ZipArchiveMode]::Create, $true)
	try {
		foreach ($entry in $files.GetEnumerator()) {
			$zipEntry = $archive.CreateEntry($entry.Key)
			$destination = $zipEntry.Open()
			try {
				$sourceStream = [System.IO.File]::OpenRead((Join-Path $root $entry.Value))
				try { $sourceStream.CopyTo($destination) }
				finally { $sourceStream.Dispose() }
			}
			finally { $destination.Dispose() }
		}
		$manifestEntry = $archive.CreateEntry('deployment-manifest.json')
		$writer = New-Object System.IO.StreamWriter($manifestEntry.Open())
		try { $writer.Write($manifest) }
		finally { $writer.Dispose() }
	}
	finally { $archive.Dispose() }
}
finally { $stream.Dispose() }

Write-Output $archivePath
