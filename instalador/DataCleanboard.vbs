' Abre DataCleanboard con la ventana negra minimizada (para cerrar la app, ciérrala desde la barra de tareas).
Set fso = CreateObject("Scripting.FileSystemObject")
carpeta = fso.GetParentFolderName(WScript.ScriptFullName)
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = carpeta
sh.Run """" & carpeta & "\DataCleanboard.bat""", 7, False
