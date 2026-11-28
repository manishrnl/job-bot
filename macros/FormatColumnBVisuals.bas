Attribute VB_Name = "FormattingMacros"
Option Explicit

Public Sub FormatColumnBVisuals()
    Dim ws As Worksheet
    Dim lastRowB As Long, lastRowF As Long, lastRowG As Long, lastRow As Long
    Dim i As Long
    Dim colIdx As Variant
    Dim cellVal As String
    Dim rawVal As Variant
    Dim numScore As Double

    Set ws = ActiveSheet

    ' Find the last used row across Columns B, F, and G
    lastRowB = ws.Cells(ws.Rows.Count, "B").End(xlUp).Row
    lastRowF = ws.Cells(ws.Rows.Count, "F").End(xlUp).Row
    lastRowG = ws.Cells(ws.Rows.Count, "G").End(xlUp).Row

    lastRow = lastRowB
    If lastRowF > lastRow Then lastRow = lastRowF
    If lastRowG > lastRow Then lastRow = lastRowG

    If lastRow < 2 Then Exit Sub

    ' Reset and base-format Column B, preserving the header in B1.
    If lastRowB >= 2 Then
        With ws.Range("B2:B" & lastRowB)
            .Interior.ColorIndex = xlNone
            .Font.ColorIndex = xlAutomatic
            .Font.Bold = True
            .HorizontalAlignment = xlCenter
            .VerticalAlignment = xlCenter
        End With

        For i = 2 To lastRowB
            cellVal = LCase(Trim(CStr(ws.Cells(i, "B").Value)))

            Select Case cellVal
                Case ""
                    ' Blank cell: no fill.
                Case "-"
                    ws.Cells(i, "B").Interior.ColorIndex = xlNone
                    ws.Cells(i, "B").Font.Bold = True
                    ws.Cells(i, "B").Font.Color = RGB(31, 78, 120)
                    ws.Cells(i, "B").HorizontalAlignment = xlCenter
                    ws.Cells(i, "B").VerticalAlignment = xlCenter
                Case "error", "login error", "invalid url"
                    ws.Cells(i, "B").Interior.Color = RGB(255, 199, 206)
                    ws.Cells(i, "B").Font.Color = RGB(156, 0, 6)
                Case "excluded", "low match", "low fit", "closed"
                    ws.Cells(i, "B").Interior.Color = RGB(255, 235, 156)
                    ws.Cells(i, "B").Font.Color = RGB(156, 101, 0)
                Case "applied"
                    ws.Cells(i, "B").Interior.Color = RGB(198, 239, 206)
                    ws.Cells(i, "B").Font.Color = RGB(0, 97, 0)
                Case "3-5 years experience", "5-7 years of experience", _
                     "7+ years of experience", "apply manually", "data scientist"
                    ws.Cells(i, "B").Interior.Color = RGB(217, 225, 242)
                    ws.Cells(i, "B").Font.Color = RGB(31, 78, 120)
                Case Else
                    ws.Cells(i, "B").Interior.Color = RGB(242, 242, 242)
                    ws.Cells(i, "B").Font.Color = RGB(51, 51, 51)
            End Select
        Next i
    End If

    ' Format Columns F and G for numeric scores and dash placeholders.
    For Each colIdx In Array(6, 7)
        With ws.Range(ws.Cells(2, colIdx), ws.Cells(lastRow, colIdx))
            .Interior.ColorIndex = xlNone
            .Font.ColorIndex = xlAutomatic
            .Font.Bold = False
            .HorizontalAlignment = xlCenter
            .VerticalAlignment = xlCenter
        End With

        For i = 2 To lastRow
            rawVal = ws.Cells(i, colIdx).Value

            If Trim(CStr(rawVal)) = "-" Then
                ws.Cells(i, colIdx).Interior.ColorIndex = xlNone
                ws.Cells(i, colIdx).Font.Bold = True
                ws.Cells(i, colIdx).Font.Color = RGB(31, 78, 120)
                ws.Cells(i, colIdx).HorizontalAlignment = xlCenter
                ws.Cells(i, colIdx).VerticalAlignment = xlCenter
            ElseIf IsNumeric(rawVal) And Not IsEmpty(rawVal) And VarType(rawVal) <> vbBoolean Then
                numScore = CDbl(rawVal)
                ws.Cells(i, colIdx).Font.Bold = True

                If numScore >= 75 Then
                    ws.Cells(i, colIdx).Interior.Color = RGB(198, 239, 206)
                    ws.Cells(i, colIdx).Font.Color = RGB(0, 97, 0)
                ElseIf numScore >= 50 Then
                    ws.Cells(i, colIdx).Interior.Color = RGB(255, 235, 156)
                    ws.Cells(i, colIdx).Font.Color = RGB(156, 101, 0)
                Else
                    ws.Cells(i, colIdx).Interior.Color = RGB(255, 199, 206)
                    ws.Cells(i, colIdx).Font.Color = RGB(156, 0, 6)
                End If
            End If
        Next i
    Next colIdx
End Sub
