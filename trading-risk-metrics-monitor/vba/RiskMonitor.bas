Attribute VB_Name = "RiskMonitor"
Option Explicit

' Daily risk monitor for risk_metrics.xlsx.
' RunDailyMonitor checks limits, checks P&L explain and writes the Report sheet.

Private Const COL_DATE As Long = 1
Private Const COL_DESK As Long = 2
Private Const COL_VAR As Long = 3
Private Const COL_VEGA As Long = 7
Private Const COL_PNL As Long = 8
Private Const COL_OUT As Long = 13

Public Sub RunDailyMonitor()
    Dim wsM As Worksheet, wsL As Worksheet
    Dim data As Variant, results() As Variant
    Dim lastRow As Long, r As Long, k As Long, lim As Long
    Dim warnAt As Double, share As Double, minGap As Double, gap As Double

    Set wsM = ThisWorkbook.Worksheets("Metrics")
    Set wsL = ThisWorkbook.Worksheets("Limits")
    lastRow = wsM.Cells(wsM.Rows.Count, COL_DATE).End(xlUp).Row
    If lastRow < 2 Then
        MsgBox "No metrics to check."
        Exit Sub
    End If

    warnAt = wsL.Range("D2").Value
    share = wsL.Range("E2").Value
    minGap = wsL.Range("F2").Value

    ' Read once, calculate in memory, write once: much faster than cell by cell.
    data = wsM.Range(wsM.Cells(2, 1), wsM.Cells(lastRow, 12)).Value
    ReDim results(1 To UBound(data, 1), 1 To 6)

    For r = 1 To UBound(data, 1)
        lim = LimitRow(wsL, CStr(data(r, COL_DESK)))
        results(r, 1) = wsL.Cells(lim, 2).Value
        results(r, 2) = LimitStatus(CDbl(data(r, COL_VAR)), CDbl(results(r, 1)), warnAt)
        results(r, 3) = wsL.Cells(lim, 3).Value
        results(r, 4) = LimitStatus(CDbl(data(r, COL_VEGA)), CDbl(results(r, 3)), warnAt)
        gap = data(r, COL_PNL)
        For k = COL_PNL + 1 To COL_PNL + 4
            gap = gap - data(r, k)
        Next k
        results(r, 5) = gap
        If Abs(gap) > share * Abs(data(r, COL_PNL)) And Abs(gap) > minGap Then
            results(r, 6) = "QUERY"
        Else
            results(r, 6) = "OK"
        End If
    Next r

    wsM.Range(wsM.Cells(2, COL_OUT), wsM.Cells(lastRow, COL_OUT + 5)).Value = results
    WriteReport data, results
End Sub

Public Function LimitStatus(ByVal amount As Double, ByVal limitValue As Double, ByVal warnAt As Double) As String
    If amount > limitValue Then
        LimitStatus = "BREACH"
    ElseIf amount > warnAt * limitValue Then
        LimitStatus = "WARNING"
    Else
        LimitStatus = "OK"
    End If
End Function

Private Function LimitRow(ByVal wsL As Worksheet, ByVal desk As String) As Long
    Dim i As Long
    For i = 2 To 50
        If wsL.Cells(i, 1).Value = desk Then
            LimitRow = i
            Exit Function
        End If
    Next i
    Err.Raise vbObjectError + 1, "LimitRow", "No limit set for desk: " & desk
End Function

Private Sub WriteReport(ByVal data As Variant, ByVal results As Variant)
    Dim ws As Worksheet, r As Long, outRow As Long
    Dim nVar As Long, nVega As Long, nQuery As Long, latest As Double

    Set ws = ThisWorkbook.Worksheets("Report")
    ws.Cells.ClearContents
    For r = 1 To UBound(data, 1)
        If results(r, 2) = "BREACH" Then nVar = nVar + 1
        If results(r, 4) = "BREACH" Then nVega = nVega + 1
        If results(r, 6) = "QUERY" Then nQuery = nQuery + 1
        If CDbl(data(r, COL_DATE)) > latest Then latest = CDbl(data(r, COL_DATE))
    Next r

    ws.Range("A1").Value = "Daily risk monitor"
    ws.Range("A2").Value = "Latest date"
    ws.Range("B2").Value = latest
    ws.Range("B2").NumberFormat = "dd mmm yyyy"
    ws.Range("A3").Value = "VaR breaches (all days)"
    ws.Range("B3").Value = nVar
    ws.Range("A4").Value = "Vega breaches (all days)"
    ws.Range("B4").Value = nVega
    ws.Range("A5").Value = "P&L queries (all days)"
    ws.Range("B5").Value = nQuery
    ws.Range("A7").Value = "Desk"
    ws.Range("B7").Value = "VaR $m"
    ws.Range("C7").Value = "VaR status"
    ws.Range("D7").Value = "Vega status"
    ws.Range("E7").Value = "P&L $m"
    ws.Range("F7").Value = "P&L check"
    outRow = 8
    For r = 1 To UBound(data, 1)
        If CDbl(data(r, COL_DATE)) = latest Then
            ws.Cells(outRow, 1).Value = data(r, COL_DESK)
            ws.Cells(outRow, 2).Value = data(r, COL_VAR)
            ws.Cells(outRow, 3).Value = results(r, 2)
            ws.Cells(outRow, 4).Value = results(r, 4)
            ws.Cells(outRow, 5).Value = data(r, COL_PNL)
            ws.Cells(outRow, 6).Value = results(r, 6)
            outRow = outRow + 1
        End If
    Next r
End Sub
