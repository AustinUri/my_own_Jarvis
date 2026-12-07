$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'
$icon = Join-Path $root 'workspace\assets\jarvis.ico'
$appId = (Get-Content -LiteralPath (Join-Path $root 'workspace\assets\app-id.txt') -Raw).Trim()
foreach ($path in @($pythonw, $icon)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing shortcut dependency $path" }
}

if (-not ('JarvisShortcutIdentity' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;

public static class JarvisShortcutIdentity {
    [StructLayout(LayoutKind.Sequential)]
    private struct PropertyKey { public Guid Format; public uint Id; }

    [StructLayout(LayoutKind.Explicit, Size = 24)]
    private struct PropertyValue {
        [FieldOffset(0)] public ushort Type;
        [FieldOffset(8)] public IntPtr String;
    }

    [ComImport, Guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99"),
     InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IPropertyStore {
        void GetCount(out uint count);
        void GetAt(uint index, out PropertyKey key);
        void GetValue(ref PropertyKey key, out PropertyValue value);
        void SetValue(ref PropertyKey key, ref PropertyValue value);
        void Commit();
    }

    public static void Set(string file, string appId) {
        var shellLink = Activator.CreateInstance(Type.GetTypeFromCLSID(
            new Guid("00021401-0000-0000-c000-000000000046")));
        var value = new PropertyValue { Type = 31, String = Marshal.StringToCoTaskMemUni(appId) };
        var key = new PropertyKey { Format = new Guid("9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3"), Id = 5 };
        try {
            var link = (IPersistFile)shellLink;
            link.Load(file, 2);
            var props = (IPropertyStore)shellLink;
            props.SetValue(ref key, ref value);
            props.Commit();
            link.Save(file, true);
        } finally {
            Marshal.FreeCoTaskMem(value.String);
            Marshal.ReleaseComObject(shellLink);
        }
    }
}
'@
}

$shell = New-Object -ComObject WScript.Shell
foreach ($folder in @([Environment]::GetFolderPath('DesktopDirectory'), [Environment]::GetFolderPath('Programs'))) {
    $path = Join-Path $folder 'JARVIS.lnk'
    $link = $shell.CreateShortcut($path)
    if ((Test-Path -LiteralPath $path) -and $link.TargetPath -ne $pythonw) {
        Write-Warning "Existing shortcut points elsewhere and was preserved: $path"
        continue
    }
    $link.TargetPath = $pythonw
    $link.Arguments = '-m main'
    $link.WorkingDirectory = $root
    $link.IconLocation = "$icon,0"
    $link.Description = 'Open JARVIS'
    $link.Save()
    [JarvisShortcutIdentity]::Set($path, $appId)
    Write-Host "JARVIS shortcut installed: $path"
}
