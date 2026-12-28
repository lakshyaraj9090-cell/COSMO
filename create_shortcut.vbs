Option Explicit
Dim shell, files, root, desktop, link, shortcut
Set shell = CreateObject("WScript.Shell")
Set files = CreateObject("Scripting.FileSystemObject")
root = files.GetParentFolderName(WScript.ScriptFullName)
desktop = shell.SpecialFolders("Desktop")
link = files.BuildPath(desktop, "COSMO.lnk")
If files.FileExists(link) Then
    WScript.Echo "COSMO shortcut already exists; leaving it unchanged."
    WScript.Quit 0
End If
Set shortcut = shell.CreateShortcut(link)
shortcut.TargetPath = shell.ExpandEnvironmentStrings("%SystemRoot%\System32\wscript.exe")
shortcut.Arguments = Chr(34) & files.BuildPath(root, "COSMO.vbs") & Chr(34)
shortcut.WorkingDirectory = root
shortcut.IconLocation = files.BuildPath(root, "cosmo.ico") & ",0"
shortcut.Description = "Launch COSMO local AI"
shortcut.Save
WScript.Echo "Created COSMO desktop shortcut."
