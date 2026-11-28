Attribute VB_Name = "ApplicationHistoryFormatting"
Option Explicit

Public Sub FormatApplicationHistory()
    Dim ws As Worksheet
    Dim lastRow As Long
    Dim i As Long
    Dim colIdx As Variant
    Dim rawScore As Variant
    Dim score As Double
    Dim statusValue As String

    Set ws = ActiveSheet
    lastRow = ws.Cells(ws.Rows.Count, "A").End(xlUp).Row
    If lastRow < 1 Then Exit Sub

    With ws.Range("A1:I" & lastRow)
        .Interior.ColorIndex = xlNone
        .Font.Name = "Calibri"
        .Font.Size = 11
        .Font.Color = RGB(51, 51, 51)
        .Font.Bold = False
        .HorizontalAlignment = xlCenter
        .VerticalAlignment = xlCenter
        .WrapText = False
        .Borders.LineStyle = xlContinuous
        .Borders.Color = RGB(255, 255, 255)
    End With

    With ws.Range("A1:I1")
        .Interior.Color = RGB(23, 54, 93)
        .Font.Color = RGB(255, 255, 255)
        .Font.Bold = True
        .HorizontalAlignment = xlCenter
        .VerticalAlignment = xlCenter
        .WrapText = True
        .RowHeight = 26
        .Borders.LineStyle = xlContinuous
        .Borders.Color = RGB(255, 255, 255)
    End With

    For i = 2 To lastRow
        If i Mod 2 = 1 Then ws.Range("A" & i & ":I" & i).Interior.Color = RGB(234, 242, 248)
        ws.Rows(i).RowHeight = 24
        ws.Cells(i, 1).NumberFormat = "ddd, mmm dd, yyyy, hh:mm"
        ws.Cells(i, 1).Font.Bold = True
        ws.Cells(i, 1).Font.Color = RGB(0, 32, 96)
        ws.Cells(i, 5).Font.Bold = True
        ws.Cells(i, 5).Font.Color = RGB(192, 0, 0)
        ws.Cells(i, 5).WrapText = True
        ws.Cells(i, 7).WrapText = True
        ws.Cells(i, 8).WrapText = True
        ws.Cells(i, 9).WrapText = True

        For Each colIdx In Array(2, 3, 4, 6, 7, 8, 9)
            If Trim(CStr(ws.Cells(i, colIdx).Value)) = "-" Or _
               Trim(CStr(ws.Cells(i, colIdx).Value)) = "N/A" Then
                ws.Cells(i, colIdx).Font.Bold = True
                ws.Cells(i, colIdx).Font.Color = RGB(0, 32, 96)
            End If
        Next colIdx

        statusValue = LCase(Trim(CStr(ws.Cells(i, 2).Value)))
        Select Case statusValue
            Case "applied"
                ws.Cells(i, 2).Interior.Color = RGB(198, 239, 206)
                ws.Cells(i, 2).Font.Color = RGB(0, 97, 0)
            Case "error", "stuck"
                ws.Cells(i, 2).Interior.Color = RGB(252, 228, 214)
                ws.Cells(i, 2).Font.Color = RGB(156, 0, 6)
            Case "draft-saved", "draft-local", "dry-run", "external", "apply manually"
                ws.Cells(i, 2).Interior.Color = RGB(221, 235, 247)
                ws.Cells(i, 2).Font.Color = RGB(31, 78, 120)
            Case "low-fit", "low-match"
                ws.Cells(i, 2).Interior.Color = RGB(255, 242, 204)
                ws.Cells(i, 2).Font.Color = RGB(156, 101, 0)
            Case "excluded"
                ws.Cells(i, 2).Interior.Color = RGB(231, 230, 230)
                ws.Cells(i, 2).Font.Color = RGB(102, 102, 102)
        End Select
        ws.Cells(i, 2).Font.Bold = True

        For Each colIdx In Array(3, 4)
            rawScore = ws.Cells(i, colIdx).Value
            If Trim(CStr(rawScore)) = "-" Then
                ws.Cells(i, colIdx).Font.Bold = True
                ws.Cells(i, colIdx).Font.Color = RGB(0, 32, 96)
            ElseIf IsNumeric(rawScore) And Not IsEmpty(rawScore) And VarType(rawScore) <> vbBoolean Then
                score = CDbl(rawScore)
                ws.Cells(i, colIdx).Font.Bold = True
                If score > 90 Then
                    ws.Cells(i, colIdx).Interior.Color = RGB(226, 240, 217)
                    ws.Cells(i, colIdx).Font.Color = RGB(0, 97, 0)
                ElseIf score >= 80 Then
                    ws.Cells(i, colIdx).Interior.Color = RGB(198, 224, 180)
                    ws.Cells(i, colIdx).Font.Color = RGB(55, 86, 35)
                ElseIf score >= 70 Then
                    ws.Cells(i, colIdx).Interior.Color = RGB(255, 242, 204)
                    ws.Cells(i, colIdx).Font.Color = RGB(156, 101, 0)
                Else
                    ws.Cells(i, colIdx).Interior.Color = RGB(252, 228, 214)
                    ws.Cells(i, colIdx).Font.Color = RGB(156, 0, 6)
                End If
            End If
        Next colIdx

        If ws.Cells(i, 7).Hyperlinks.Count > 0 Then
            ws.Cells(i, 7).Font.Color = RGB(5, 99, 193)
            ws.Cells(i, 7).Font.Underline = xlUnderlineStyleSingle
        End If
        If ws.Cells(i, 8).Hyperlinks.Count > 0 Then
            ws.Cells(i, 8).Font.Color = RGB(0, 128, 0)
            ws.Cells(i, 8).Font.Underline = xlUnderlineStyleSingle
        End If
        If ws.Cells(i, 9).Hyperlinks.Count > 0 Then
            ws.Cells(i, 9).Font.Color = RGB(5, 99, 193)
            ws.Cells(i, 9).Font.Underline = xlUnderlineStyleSingle
        End If
    Next i

    ws.Columns("A").ColumnWidth = 19
    ws.Columns("B").ColumnWidth = 16
    ws.Columns("C").ColumnWidth = 11
    ws.Columns("D").ColumnWidth = 10
    ws.Columns("E").ColumnWidth = 34
    ws.Columns("F").ColumnWidth = 26
    ws.Columns("G").ColumnWidth = 44
    ws.Columns("H").ColumnWidth = 44
    ws.Columns("I").ColumnWidth = 30
    If ws.AutoFilterMode Then ws.AutoFilterMode = False
    ws.Range("A1:I" & lastRow).AutoFilter
    ws.Activate
    ActiveWindow.FreezePanes = False
    ws.Range("B2").Select
    ActiveWindow.FreezePanes = True
End Sub
