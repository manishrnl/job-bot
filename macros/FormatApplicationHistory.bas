Attribute VB_Name = "ApplicationHistoryAutoFormatting"
Option Explicit

Public Sub Auto_Open()
    Dim openingSheet As Worksheet
    Set openingSheet = ActiveSheet
    DeleteNARows
    ApplyApplicationHistoryFormatting
    If Not openingSheet Is Nothing Then openingSheet.Activate
End Sub

Private Sub ApplyApplicationHistoryFormatting()
    Dim ws As Worksheet
    Dim lastCell As Range
    Dim tableRange As Range
    Dim dataRange As Range
    Dim lastRow As Long, lastCol As Long
    Dim dateCol As Long, statusCol As Long, scoreCol As Long, fitCol As Long
    Dim titleCol As Long, companyCol As Long, urlCol As Long, resumeCol As Long, duplicateCol As Long
    Dim noteCol As Long
    Dim colIndex As Long, rowIndex As Long
    Dim scoreCell As Range
    Dim statusValue As String, duplicateValue As String
    Dim target As String, displayText As String, linkTarget As String
    Dim prevScreenUpdating As Boolean
    Dim prevEnableEvents As Boolean

    prevScreenUpdating = Application.ScreenUpdating
    prevEnableEvents = Application.EnableEvents
    Application.ScreenUpdating = False
    Application.EnableEvents = False

    On Error GoTo Cleanup

    Set ws = ThisWorkbook.Worksheets("Applications")
    Set lastCell = ws.Cells.Find(What:="*", After:=ws.Cells(1, 1), _
        LookIn:=xlFormulas, LookAt:=xlPart, SearchOrder:=xlByRows, _
        SearchDirection:=xlPrevious, MatchCase:=False)
    If lastCell Is Nothing Then GoTo Cleanup

    lastRow = lastCell.Row
    lastCol = ws.Cells(1, ws.Columns.Count).End(xlToLeft).Column
    If lastCol < 1 Then GoTo Cleanup

    Set tableRange = ws.Range(ws.Cells(1, 1), ws.Cells(lastRow, lastCol))
    tableRange.WrapText = True

    dateCol = FindHeaderColumn(ws, "date", "when", "applied date")
    statusCol = FindHeaderColumn(ws, "status", "application status")
    scoreCol = FindHeaderColumn(ws, "ats score", "score")
    fitCol = FindHeaderColumn(ws, "fit", "fit score")
    titleCol = FindHeaderColumn(ws, "job title", "title", "position")
    companyCol = FindHeaderColumn(ws, "company", "employer")
    urlCol = FindHeaderColumn(ws, "linkedin job", "job link", "job url", "url", "link")
    resumeCol = FindHeaderColumn(ws, "resume pdf", "resume", "cv", "resume file", "resume link")
    noteCol = FindHeaderColumn(ws, "note", "notes", "reason")
    duplicateCol = FindHeaderColumn(ws, "duplicate job", "duplicate jobs", "duplicate")

    If duplicateCol > 0 Then
        With ws.Cells(1, duplicateCol)
            .Interior.Color = RGB(31, 78, 121)
            .Font.Color = RGB(255, 255, 255)
            .Font.Bold = True
            .HorizontalAlignment = xlCenter
            .WrapText = True
        End With
        ws.Columns(duplicateCol).ColumnWidth = 15
    End If

    With tableRange.Borders
        .LineStyle = xlContinuous
        .Weight = xlSmall
        .Color = RGB(191, 191, 191)
    End With

    If lastRow > 1 Then
        Set dataRange = ws.Range(ws.Cells(2, 1), ws.Cells(lastRow, lastCol))
        With dataRange
            .Interior.ColorIndex = xlNone
            .Font.Name = "Calibri"
            .Font.Size = 11
            .Font.Color = RGB(51, 51, 51)
            .Font.Bold = False
            .HorizontalAlignment = xlCenter
            .VerticalAlignment = xlCenter
            .WrapText = True
        End With
        With dataRange.Borders
            .LineStyle = xlContinuous
            .Weight = xlThin
            .Color = RGB(191, 191, 191)
        End With
    End If

    For rowIndex = 2 To lastRow
        If rowIndex Mod 2 = 1 Then
            ws.Range(ws.Cells(rowIndex, 1), ws.Cells(rowIndex, lastCol)).Interior.Color = RGB(234, 242, 248)
        End If
        ws.Range(ws.Cells(rowIndex, 1), ws.Cells(rowIndex, lastCol)).WrapText = True
        ws.Rows(rowIndex).RowHeight = 35

        If dateCol > 0 Then
            With ws.Cells(rowIndex, dateCol)
                .NumberFormat = "ddd, mmm dd, yyyy, hh:mm"
                .Font.Bold = True
                .Font.Color = RGB(0, 32, 96)
                .WrapText = True
            End With
        End If

        If titleCol > 0 Then
            With ws.Cells(rowIndex, titleCol)
                .Font.Bold = True
                .Font.Color = RGB(156, 0, 6)
                .WrapText = True
            End With
        End If

        If companyCol > 0 Then
            With ws.Cells(rowIndex, companyCol)
                .Font.Color = RGB(156, 0, 6)
                .WrapText = True
            End With
        End If

        If resumeCol > 0 Then
            With ws.Cells(rowIndex, resumeCol)
                If .Hyperlinks.Count > 0 Then .Hyperlinks.Delete
                .Font.Color = RGB(0, 97, 0)
                .Font.Underline = False
                .WrapText = True
            End With
        End If

        If urlCol > 0 Then
            With ws.Cells(rowIndex, urlCol)
                displayText = CStr(.Value)
                target = displayText
                If .Hyperlinks.Count > 0 Then
                    If Len(.Hyperlinks(1).Address) > 0 Then target = .Hyperlinks(1).Address
                End If
                If LCase$(Left$(target, 15)) = "microsoft-edge:" Then target = Mid$(target, 16)
                If LCase$(Left$(target, 4)) = "www." Then target = "https://" & target
                If LCase$(Left$(target, 13)) = "linkedin.com/" Then target = "https://www." & target
                If LCase$(Left$(target, 8)) = "https://" Or LCase$(Left$(target, 7)) = "http://" Then
                    If Len(displayText) = 0 Or LCase$(Left$(displayText, 4)) = "www." Or _
                       LCase$(Left$(displayText, 8)) = "https://" Or LCase$(Left$(displayText, 7)) = "http://" Then
                        displayText = target
                    End If
                    If .Hyperlinks.Count > 0 Then .Hyperlinks.Delete
                    linkTarget = target
                    If InStr(1, target, "linkedin.com/", vbTextCompare) > 0 Then
                        linkTarget = "microsoft-edge:" & target
                    End If
                    ws.Hyperlinks.Add Anchor:=ws.Cells(rowIndex, urlCol), Address:=linkTarget, _
                        TextToDisplay:=displayText
                        With ws.Cells(rowIndex, urlCol)
                        .Font.Color = RGB(5, 99, 193)
                        .WrapText = True
                        .Font.Underline = False
                        .HorizontalAlignment = xlCenter
                    End With
                End If
            End With
        End If

        If statusCol > 0 Then
            With ws.Cells(rowIndex, statusCol)
                statusValue = LCase$(Trim$(CStr(.Value)))
                .Font.Bold = True
                .WrapText = True
                Select Case statusValue
                    Case "-"
                        .Interior.ColorIndex = xlNone
                        .Font.Color = RGB(31, 78, 120)
                    Case "error", "login error", "invalid url", "stuck"
                        .Interior.Color = RGB(255, 199, 206)
                        .Font.Color = RGB(156, 0, 6)
                    Case "excluded", "low match", "low fit", "closed", "low-match", "low-fit"
                        .Interior.Color = RGB(255, 235, 156)
                        .Font.Color = RGB(156, 101, 0)
                    Case "applied"
                        .Interior.Color = RGB(198, 239, 206)
                        .Font.Color = RGB(0, 97, 0)
                    Case "3-5 years experience", "5-7 years of experience", "7+ years of experience", _
                         "apply manually", "apply_manually", "data scientist", _
                         "draft-saved", "draft-local", "dry-run", "external"
                        .Interior.Color = RGB(221, 235, 247)
                        .Font.Color = RGB(31, 78, 120)
                    Case Else
                        If Len(statusValue) > 0 Then
                            .Interior.Color = RGB(242, 242, 242)
                            .Font.Color = RGB(51, 51, 51)
                        End If
                End Select
            End With
        End If

        For Each scoreCell In ws.Range(ws.Cells(rowIndex, 1), ws.Cells(rowIndex, lastCol))
            scoreCell.WrapText = True
            If scoreCell.Column = scoreCol Or scoreCell.Column = fitCol Then
                If Trim$(CStr(scoreCell.Value)) = "-" Then
                    scoreCell.Interior.Color = RGB(255, 235, 156)
                    scoreCell.Font.Color = RGB(156, 101, 0)
                    scoreCell.Font.Bold = True
                ElseIf IsNumeric(scoreCell.Value) And Not IsEmpty(scoreCell.Value) And _
                       VarType(scoreCell.Value) <> vbBoolean Then
                    scoreCell.Font.Bold = True
                    If CDbl(scoreCell.Value) >= 75 Then
                        scoreCell.Interior.Color = RGB(198, 239, 206)
                        scoreCell.Font.Color = RGB(0, 97, 0)
                    ElseIf CDbl(scoreCell.Value) >= 50 Then
                        scoreCell.Interior.Color = RGB(255, 235, 156)
                        scoreCell.Font.Color = RGB(156, 101, 0)
                    Else
                        scoreCell.Interior.Color = RGB(255, 199, 206)
                        scoreCell.Font.Color = RGB(156, 0, 6)
                    End If
                End If
            End If
        Next scoreCell

        If noteCol > 0 Then
            With ws.Cells(rowIndex, noteCol)
                .WrapText = True
                .Font.Color = RGB(105, 17, 7)
            End With
        End If

        If duplicateCol > 0 Then
            With ws.Cells(rowIndex, duplicateCol)
                duplicateValue = LCase$(Trim$(CStr(.Value)))
                .HorizontalAlignment = xlCenter
                .VerticalAlignment = xlCenter
                .WrapText = True
                If duplicateValue = "duplicate" Then
                    .Interior.Color = RGB(255, 199, 206)
                    .Font.Color = RGB(156, 0, 6)
                    .Font.Bold = True
                ElseIf duplicateValue = "unique" Or duplicateValue = "no" Then
                    .Interior.Color = RGB(198, 239, 206)
                    .Font.Color = RGB(0, 97, 0)
                    .Font.Bold = True
                End If
            End With
        End If

        ws.Rows(rowIndex).RowHeight = 45
    Next rowIndex

    If dateCol > 0 Then ws.Columns(dateCol).ColumnWidth = 24
    If statusCol > 0 Then ws.Columns(statusCol).ColumnWidth = 10
    If scoreCol > 0 Then ws.Columns(scoreCol).ColumnWidth = 6
    If fitCol > 0 Then ws.Columns(fitCol).ColumnWidth = 6
    If titleCol > 0 Then ws.Columns(titleCol).ColumnWidth = 25
    If companyCol > 0 Then ws.Columns(companyCol).ColumnWidth = 25
    If urlCol > 0 Then ws.Columns(urlCol).ColumnWidth = 20
    If resumeCol > 0 Then ws.Columns(resumeCol).ColumnWidth = 26
    If noteCol > 0 Then ws.Columns(noteCol).ColumnWidth = 17

    If Not ThisWorkbook.Windows(1) Is Nothing Then
        If ThisWorkbook.Windows(1).View = xlNormalView Then
            ws.Activate
            ThisWorkbook.Windows(1).FreezePanes = False
            ws.Range("B2").Select
            ThisWorkbook.Windows(1).FreezePanes = True
        End If
    End If

Cleanup:
    Application.EnableEvents = prevEnableEvents
    Application.ScreenUpdating = prevScreenUpdating
End Sub

Private Function FindHeaderColumn(ws As Worksheet, ParamArray headerNames() As Variant) As Long
    Dim columnIndex As Long
    Dim candidate As Variant
    Dim lastHeader As Long
    Dim headerValue As String

    lastHeader = ws.Cells(1, ws.Columns.Count).End(xlToLeft).Column
    For columnIndex = 1 To lastHeader
        headerValue = LCase$(Trim$(CStr(ws.Cells(1, columnIndex).Value)))
        For Each candidate In headerNames
            If headerValue = LCase$(CStr(candidate)) Then
                FindHeaderColumn = columnIndex
                Exit Function
            End If
        Next candidate
    Next columnIndex
End Function

Public Sub DeleteNARows()
    Dim ws As Worksheet
    Dim col As Range
    Dim i As Long
    Dim prevEnableEvents As Boolean
    Dim errorNumber As Long
    Dim errorDescription As String
    Dim errorSource As String

    prevEnableEvents = Application.EnableEvents
    Err.Clear
    On Error GoTo CleanUp
    Application.EnableEvents = False
    Set ws = ThisWorkbook.Worksheets("Applications")
    Set col = ws.Rows(1).Find(What:="Resume PDF", LookIn:=xlValues, LookAt:=xlWhole, _
        SearchOrder:=xlByColumns, SearchDirection:=xlNext, MatchCase:=False)

    If col Is Nothing Then
        MsgBox "Column 'Resume PDF' not found on the Applications sheet!"
        GoTo CleanUp
    End If

    For i = ws.Cells(ws.Rows.Count, col.Column).End(xlUp).Row To 2 Step -1
        If IsNACell(ws.Cells(i, col.Column)) Then
            ws.Rows(i).Delete
        End If
    Next i

CleanUp:
    errorNumber = Err.Number
    errorDescription = Err.Description
    errorSource = Err.Source
    Application.EnableEvents = prevEnableEvents
    If errorNumber <> 0 Then Err.Raise errorNumber, errorSource, errorDescription
End Sub

Public Sub DeleteNARowsForChangedCells(ByVal ws As Worksheet, ByVal Target As Range)
    Dim col As Range
    Dim changedResumeCells As Range
    Dim i As Long
    Dim prevEnableEvents As Boolean
    Dim errorNumber As Long
    Dim errorDescription As String
    Dim errorSource As String

    Set col = ws.Rows(1).Find(What:="Resume PDF", LookIn:=xlValues, LookAt:=xlWhole, _
        SearchOrder:=xlByColumns, SearchDirection:=xlNext, MatchCase:=False)
    If col Is Nothing Then
        MsgBox "Column 'Resume PDF' not found on the " & ws.Name & " sheet!"
        Exit Sub
    End If

    Set changedResumeCells = Application.Intersect(Target, ws.Columns(col.Column))
    If changedResumeCells Is Nothing Then Exit Sub

    prevEnableEvents = Application.EnableEvents
    Err.Clear
    On Error GoTo CleanUp
    Application.EnableEvents = False

    For i = ws.Cells(ws.Rows.Count, col.Column).End(xlUp).Row To 2 Step -1
        If Not Application.Intersect(changedResumeCells, ws.Cells(i, col.Column)) Is Nothing Then
            If IsNACell(ws.Cells(i, col.Column)) Then ws.Rows(i).Delete
        End If
    Next i

CleanUp:
    errorNumber = Err.Number
    errorDescription = Err.Description
    errorSource = Err.Source
    Application.EnableEvents = prevEnableEvents
    If errorNumber <> 0 Then Err.Raise errorNumber, errorSource, errorDescription
End Sub

Private Function IsNACell(ByVal cell As Range) As Boolean
    If Not IsError(cell.Value2) Then
        IsNACell = (StrComp(Trim$(CStr(cell.Value2)), "N/A", vbTextCompare) = 0)
    End If
End Function