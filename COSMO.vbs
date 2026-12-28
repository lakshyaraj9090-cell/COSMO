Option Explicit
Dim shell, files, folder, python, script
Set shell = CreateObject("WScript.Shell")
Set files = CreateObject("Scripting.FileSystemObject")
folder = files.GetParentFolderName(WScript.ScriptFullName)
python = files.BuildPath(folder, "venv\Scripts\pythonw.exe")
script = files.BuildPath(folder, "galaxy_app.py")
If Not files.FileExists(python) Or Not files.FileExists(script) Then
    MsgBox "COSMO files are missing. Keep the launcher in the project folder.", 16, "COSMO"
    WScript.Quit 1
End If
shell.CurrentDirectory = folder
shell.Run Chr(34) & python & Chr(34) & " " & Chr(34) & script & Chr(34), 1, False
