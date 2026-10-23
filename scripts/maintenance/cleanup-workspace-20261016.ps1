param([switch]$Execute)
$ErrorActionPreference = 'Stop'
$repoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$receiptRoot = Join-Path $repoRoot 'tmp/t139'
$manualRoot = Join-Path $repoRoot '_delete-manually-20261016'
New-Item -ItemType Directory -Path $receiptRoot -Force | Out-Null

Add-Type -TypeDefinition @'
using System;using System.IO;using System.Collections.Generic;
public static class Cleanup139Inventory {
 public static string[] Files(string root) {
  var result=new List<string>();var dirs=new Stack<string>();dirs.Push(root);
  while(dirs.Count>0){try{foreach(var p in new DirectoryInfo(dirs.Pop()).EnumerateFileSystemInfos()){
   if((p.Attributes&FileAttributes.ReparsePoint)!=0)continue;
   if(p is DirectoryInfo)dirs.Push(p.FullName);else result.Add(p.FullName);
  }}catch(UnauthorizedAccessException){}catch(IOException){}}
  return result.ToArray();
 }
 public static string[] Targets(string root) {
  var result=new List<string>();var dirs=new Stack<string>();dirs.Push(root);
  while(dirs.Count>0){var dir=dirs.Pop();try{foreach(var p in new DirectoryInfo(dir).EnumerateDirectories()){
   if((p.Attributes&FileAttributes.ReparsePoint)!=0)continue;
   if(p.Name==".git"||p.Name==".venv"||p.Name=="node_modules"||p.FullName.StartsWith(root+"\\_delete-manually-"))continue;
   bool temp=p.FullName.StartsWith(root+"\\tmp\\",StringComparison.OrdinalIgnoreCase);
   bool cache=p.Name=="__pycache__"||p.Name==".mypy_cache"||p.Name==".ruff_cache"||p.Name==".pytest_cache"||p.Name==".pytest_tmp";
   bool fixture=temp&&p.Name.StartsWith("test_",StringComparison.Ordinal);
   if(temp&&!fixture){try{bool any=false,only=true;foreach(var c in p.EnumerateFileSystemInfos()){
    if(c.Name.StartsWith("test_"))any=true;else if(c.Name!=".lock")only=false;
   }fixture=any&&only;}catch(UnauthorizedAccessException){fixture=p.Name.StartsWith("pytest-");}}
   if(cache||fixture){result.Add(p.FullName);continue;}dirs.Push(p.FullName);
  }}catch(UnauthorizedAccessException){}catch(IOException){}}
  return result.ToArray();
 }
 public static void UnlinkReparse(string root) {
  var dirs=new Stack<string>();dirs.Push(root);
  while(dirs.Count>0){foreach(var p in new DirectoryInfo(dirs.Pop()).EnumerateFileSystemInfos()){
   if((p.Attributes&FileAttributes.ReparsePoint)!=0){
    if(p is DirectoryInfo)Directory.Delete(p.FullName,false);else File.Delete(p.FullName);
   }else if(p is DirectoryInfo)dirs.Push(p.FullName);
  }}
 }
}
'@

function Save-Json($Path, $Value) {
    [IO.File]::WriteAllText($Path, (ConvertTo-Json -InputObject $Value -Depth 12), [Text.UTF8Encoding]::new($false))
}
function Assert-Scoped($Path) {
    $resolved = [IO.Path]::GetFullPath($Path)
    if (-not $resolved.StartsWith($repoRoot + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Cleanup target escapes workspace'
    }
    $relative = $resolved.Substring($repoRoot.Length + 1)
    if ($relative -match '^(data|\.git|\.venv|node_modules|packages|apps)($|\\)' -and
        $relative -notmatch '(^|\\)(__pycache__|\.pytest_cache|\.ruff_cache|\.mypy_cache)($|\\)') {
        throw "Protected cleanup target: $relative"
    }
    $current = [IO.DirectoryInfo]::new($resolved)
    while ($null -ne $current -and $current.FullName -ne $repoRoot) {
        if ($current.Exists -and ($current.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Reparse cleanup ancestor: $relative"
        }
        $current = $current.Parent
    }
    return $resolved
}

$manifestPath = Join-Path $receiptRoot 'cleanup-manifest.json'
if (-not $Execute) {
    if (Test-Path -LiteralPath $manifestPath) { throw 'Existing manifest: do not reset inventory' }
    $targets = @([Cleanup139Inventory]::Targets($repoRoot) | Sort-Object -Unique)
    # Reject any tracked path under a target; no source files are disposable by name alone.
    $tracked = @(git -C $repoRoot ls-files)
    $actions = @(); $targetFiles = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($path in $targets) {
        $absolute = Assert-Scoped $path
        $relative = $absolute.Substring($repoRoot.Length + 1).Replace('\','/')
        if (@($tracked | Where-Object { $_ -eq $relative -or $_.StartsWith($relative+'/') }).Count) {
            throw "Tracked file in target $relative"
        }
        $files = @([Cleanup139Inventory]::Files($absolute)); $bytes = 0L
        foreach ($file in $files) { $bytes += [IO.FileInfo]::new($file).Length; [void]$targetFiles.Add($file) }
        $actions += [pscustomobject]@{Path=$absolute;Relative=$relative;Files=$files.Count;BytesBefore=$bytes;Reason='Regenerable cache or pytest fixture; not experiment output'}
    }
    $allFiles = @([Cleanup139Inventory]::Files($repoRoot)); $total = 0L; $protected = @{}
    foreach ($file in $allFiles) {
        $total += [IO.FileInfo]::new($file).Length
        $rel = $file.Substring($repoRoot.Length+1)
        if ($targetFiles.Contains($file)) { continue }
        # Do not open credentials, dependency installs or Git internals. Preserve all other
        # data and experimental artifacts with hashes, including untracked and failed runs.
        if ($rel -match '^(data\\|tmp\\|output\\)' -and
            $rel -notmatch '(^|\\)(\.env[^\\]*|[^\\]*\.(key|pem)|token[^\\]*)$' -and
            -not $rel.StartsWith('tmp\t139\')) {
            $protected[$rel] = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
        }
    }
    Save-Json $manifestPath @{Task='T139';Root=$repoRoot;BeforeLogicalBytes=$total;Targets=$actions;ProtectedHashes=$protected;Created='2026-10-16';ProtectedScope='All readable retained data/tmp/output, excluding credential basenames; no reparse traversal'}
    $actions | Sort-Object BytesBefore -Descending | Select-Object -First 15 Relative,Files,@{n='GiB';e={[math]::Round($_.BytesBefore/1GB,3)}} | Format-Table -AutoSize
    'TARGETS: '+$actions.Count+'; disposable GiB: '+[math]::Round(($actions|Measure-Object BytesBefore -Sum).Sum/1GB,3)+'; protected files: '+$protected.Count
    exit 0
}

if (-not (Test-Path -LiteralPath $manifestPath)) { throw 'Inventory must run before Execute' }
$resultsPath = Join-Path $receiptRoot 'cleanup-results.json'
if (Test-Path -LiteralPath $resultsPath) { throw 'Existing results: never silently repeat cleanup' }
$manifest = Get-Content -LiteralPath $manifestPath -Encoding UTF8 -Raw | ConvertFrom-Json
if ($manifest.Root -ne $repoRoot) { throw 'Inventory root mismatch' }
$results = [Collections.Generic.List[object]]::new()
foreach ($action in $manifest.Targets) {
    $path = Assert-Scoped $action.Path
    $outcome = 'ABSENT'; $failure = $null; $destination = $null
    if (Test-Path -LiteralPath $path) {
        try {
            [Cleanup139Inventory]::UnlinkReparse($path)
            Remove-Item -LiteralPath $path -Recurse -Force -ErrorAction Stop
            $outcome = 'DELETED'
        } catch {
            $failure = $_.Exception.GetType().Name
            try {
                New-Item -ItemType Directory -Path $manualRoot -Force | Out-Null
                $destination = Join-Path $manualRoot ($action.Relative.Replace('/','__'))
                [void](Assert-Scoped $destination)
                if (Test-Path -LiteralPath $destination) { throw 'Manual destination already exists' }
                Move-Item -LiteralPath $path -Destination $destination -ErrorAction Stop
                $outcome = 'MOVED_FOR_MANUAL_DELETE'
            } catch { $outcome = 'BLOCKED_AT_ORIGINAL_PATH'; $destination = $null }
        }
    }
    $results.Add([pscustomobject]@{Original=$path;Outcome=$outcome;Destination=$destination;BytesBefore=$action.BytesBefore;Failure=$failure})
    Save-Json $resultsPath @($results.ToArray())
}
$hashMismatch = @()
foreach ($property in $manifest.ProtectedHashes.PSObject.Properties) {
    $path = Join-Path $repoRoot $property.Name
    if (-not (Test-Path -LiteralPath $path) -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $property.Value) { $hashMismatch += $property.Name }
}
$after = 0L
foreach ($file in [Cleanup139Inventory]::Files($repoRoot)) { $after += [IO.FileInfo]::new($file).Length }
$summary = @{Task='T139';BeforeLogicalBytes=$manifest.BeforeLogicalBytes;AfterLogicalBytes=$after;LogicalBytesReduced=$manifest.BeforeLogicalBytes-$after;Outcomes=@($results|Group-Object Outcome|ForEach-Object{@{Outcome=$_.Name;Count=$_.Count}});ProtectedFiles=@($manifest.ProtectedHashes.PSObject.Properties).Count;HashMismatches=$hashMismatch;ManualRoot=$manualRoot}
Save-Json (Join-Path $receiptRoot 'cleanup-summary.json') $summary
$blocked = @($results | Where-Object Outcome -ne 'DELETED' | Where-Object Outcome -ne 'ABSENT')
if ($blocked.Count) {
    New-Item -ItemType Directory -Path $manualRoot -Force | Out-Null
    Save-Json (Join-Path $manualRoot 'manual-delete-manifest.json') $blocked
    [IO.File]::WriteAllText((Join-Path $manualRoot 'README.txt'), "T139: Only audited disposable caches/pytest fixtures. See manual-delete-manifest.json. MOVED entries can be deleted here; BLOCKED entries remain at Original. No ACL changes or process termination performed. Model/index/experiment records were not moved.", [Text.UTF8Encoding]::new($false))
}
$summary | ConvertTo-Json -Depth 6
if ($hashMismatch.Count) { throw 'Protected hash mismatch after cleanup' }
