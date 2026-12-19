# Open Project_Report.docx in Word, refresh the table of contents with Word's own pagination, save.
param($src)
$w = New-Object -ComObject Word.Application
$w.Visible = $false
try {
  $d = $w.Documents.Open($src)
  $d.TablesOfContents | ForEach-Object { $_.Update() }
  $d.Fields.Update() | Out-Null
  "pages=" + $d.ComputeStatistics(2)
  $d.Save()
  $d.Close()
} finally { $w.Quit() }
