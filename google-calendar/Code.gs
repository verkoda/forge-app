// SHOP BRAIN — private, read-only calendar bridge.
// Script properties: SHOP_BRAIN_KEY (64 lowercase hex characters), CALENDAR_IDS (optional comma-separated IDs, default primary).
function result_(value) {
  return ContentService.createTextOutput(JSON.stringify(value)).setMimeType(ContentService.MimeType.JSON);
}
function equal_(a,b) {
  if(typeof a!=='string'||typeof b!=='string'||a.length!==b.length)return false;
  var diff=0; for(var i=0;i<a.length;i++)diff|=a.charCodeAt(i)^b.charCodeAt(i);
  return diff===0;
}
function doGet() { return result_({ok:false,error:'POST required'}); }
function doPost(e) {
  try {
    var raw=e&&e.postData&&e.postData.contents;
    if(!raw||raw.length>4096)return result_({ok:false,error:'Invalid request'});
    var req=JSON.parse(raw);
    var props=PropertiesService.getScriptProperties();
    var key=props.getProperty('SHOP_BRAIN_KEY')||'';
    if(!/^[0-9a-f]{64}$/.test(key)||!equal_(req.key,key))return result_({ok:false,error:'Unauthorized'});
    if(req.action!=='calendar')return result_({ok:false,error:'Unknown action'});
    var tz=Session.getScriptTimeZone();
    if(!/^\d{4}-\d{2}-\d{2}$/.test(req.from)||!/^\d{4}-\d{2}-\d{2}$/.test(req.to))return result_({ok:false,error:'Invalid dates'});
    var from=Utilities.parseDate(req.from,tz,'yyyy-MM-dd'),to=Utilities.parseDate(req.to,tz,'yyyy-MM-dd');
    if(!isFinite(+from)||!isFinite(+to)||to<=from||(to-from)>96*86400000)return result_({ok:false,error:'Invalid date range'});
    var ids=(props.getProperty('CALENDAR_IDS')||'primary').split(',').map(function(s){return s.trim();}).filter(Boolean);
    var labels=(props.getProperty('CALENDAR_LABELS')||'').split(',').map(function(s){return s.trim().slice(0,32);});
    if(ids.length>10)return result_({ok:false,error:'Too many calendars'});
    var rows=[];
    var day=function(d){return Utilities.formatDate(d,tz,'yyyy-MM-dd');};
    function nextDay(k){var d=new Date(k+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+1);return d.toISOString().slice(0,10);}
    ids.filter(function(id,i){return ids.indexOf(id)===i;}).forEach(function(id){
      var cal=id==='primary'?CalendarApp.getDefaultCalendar():CalendarApp.getCalendarById(id);
      if(!cal)throw Error('Calendar unavailable');
      cal.getEvents(from,to).forEach(function(ev){
        var all=ev.isAllDayEvent(), start=all?ev.getAllDayStartDate():ev.getStartTime(), end=all?ev.getAllDayEndDate():ev.getEndTime();
        var first=day(start),last=all?day(new Date(+end-1)):day(new Date(Math.max(+start,+end-1)));
        var k=first<req.from?req.from:first;
        var title=ev.getVisibility()===CalendarApp.Visibility.PRIVATE?'Busy':(ev.getTitle()||'Busy');
        while(k<=last&&k<req.to){
          var time=all?'':k===first?Utilities.formatDate(start,tz,'h:mm a'):'Continues';
          rows.push({calendarIndex:ids.indexOf(id),calendarLabel:labels[ids.indexOf(id)]||'Google',id:ids.indexOf(id)+'|'+ev.getId()+'|'+start.getTime()+'|'+k,title:String(title).slice(0,250),date:k,time:time,sortTime:all||k!==first?'00:00':Utilities.formatDate(start,tz,'HH:mm'),source:'google'});
          if(rows.length>2500)throw Error('Too many events');
          k=nextDay(k);
        }
      });
    });
    rows.sort(function(a,b){return (a.date+a.sortTime).localeCompare(b.date+b.sortTime);});
    return result_({ok:true,events:rows,timezone:tz,updatedAt:new Date().toISOString()});
  } catch(err) { return result_({ok:false,error:'Calendar bridge error; check calendar IDs, authorization and date range'}); }
}
// Run once in the Apps Script editor to grant read-only calendar access.
function authorizeCalendar() {
  CalendarApp.getDefaultCalendar().getEvents(new Date(),new Date(Date.now()+86400000));
}
