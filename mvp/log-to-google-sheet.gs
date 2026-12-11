// Paste into a Google Sheet: Extensions > Apps Script. Then Deploy > New deployment > Web app
// (Execute as: Me, Who has access: Anyone). Copy the Web app URL into Streamlit secrets as LOG_WEBHOOK_URL.
// Each tap in the Next-booking helper becomes one row. No names, phones or emails are sent.
var COLS = ['ts', 'session', 'event', 'scenario', 'view', 'kind', 'date', 'time', 'pro', 'helpful', 'how', 'situation'];

function doPost(e) {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sh = ss.getSheetByName('log') || ss.insertSheet('log');
  if (sh.getLastRow() === 0) sh.appendRow(COLS.concat(['other']));
  var d = JSON.parse(e.postData.contents);
  var row = COLS.map(function (k) { var v = d[k]; delete d[k]; return v === undefined ? '' : v; });
  row.push(JSON.stringify(d));
  sh.appendRow(row);
  return ContentService.createTextOutput('ok');
}
