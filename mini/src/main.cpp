#include <Arduino.h>
#include <TFT_eSPI.h>
#include <WiFi.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <NetworkClientSecure.h>
#include <Update.h>

constexpr unsigned BUILD=301;
constexpr size_t PIXELS=320*240;
TFT_eSPI lcd;
Preferences prefs;
static uint16_t palette[256], row[320];
uint8_t *frame;
String ssid, password, key, shown;
IPAddress host;
uint32_t lastFrame, nextPoll, retryWifi;
bool online=false, mdns=false;
unsigned failures=0;

void status(const String &message){
  if(shown==message) return;
  shown=message;
  online=false;
  lcd.fillScreen(TFT_BLACK);
  lcd.setTextColor(TFT_GREEN);
  lcd.drawCentreString("FORGE MINI",160,95,1);
  lcd.setTextColor(TFT_WHITE);
  lcd.drawCentreString(message,160,128,1);
}
void displayFrame(){
  lcd.startWrite();
  lcd.setAddrWindow(0,0,320,240);
  for(int y=0;y<240;y++){
    for(int x=0;x<320;x++) row[x]=palette[frame[y*320+x]];
    lcd.pushColors(row,320,true);
  }
  lcd.endWrite();
  lastFrame=millis();
  online=true;
  shown="";
}
String unhex(String h){
  String r;
  if(h.length()%2) return "";
  for(unsigned i=0;i<h.length();i+=2){
    if(!isxdigit(h[i]) || !isxdigit(h[i+1])) return "";
    r+=(char)strtol(h.substring(i,i+2).c_str(),nullptr,16);
  }
  return r;
}
void provision(){
  String cmd=Serial.readStringUntil('\n');
  if(cmd=="WHO") Serial.printf("FORGE-%012llx\n",ESP.getEfuseMac());
  if(!cmd.startsWith("SET ")) return;
  int a=cmd.indexOf(' ',4), b=cmd.indexOf(' ',a+1);
  if(a<5 || b<=a) return;
  String s=unhex(cmd.substring(4,a)),p=unhex(cmd.substring(a+1,b)),k=cmd.substring(b+1);
  if(!s.length() || s.length()>32 || p.length()<8 || p.length()>63 || k.length()!=64) return;
  if(!prefs.putString("ssid",s)||!prefs.putString("password",p)||!prefs.putString("key",k)) return;
  Serial.println("SAVED");
  Serial.flush();
  delay(150);
  ESP.restart();
}
// A TLS record can end between any two pixels. Wait for the next record.
bool readFully(NetworkClientSecure &client, uint8_t *dest, size_t count){
  uint32_t last=millis();
  while(count){
    int n=client.available();
    if(n>0){
      int got=client.read(dest,min(count,(size_t)n));
      if(got>0){
        dest+=got;
        count-=got;
        last=millis();
        continue;
      }
    }
    if(millis()-last>8000 || !client.connected()) return false;
    delay(2);
  }
  return true;
}
bool receiveFrame(){
  if(!mdns) mdns=MDNS.begin("forge-mini");
  if(!host || failures>=3){
    IPAddress discovered=mdns ? MDNS.queryHost("homestead-pi",1800) : IPAddress();
    host=discovered ? discovered : IPAddress();
  }
  NetworkClientSecure client;
  client.setPreSharedKey("forge-mini",key.c_str());
  client.setHandshakeTimeout(6);
  client.setTimeout(8000);
  if(!client.connect(host,8766,5000)){ Serial.println("ERROR TLS"); return false; }
  client.printf("MINI %u\n",BUILD);
  String header=client.readStringUntil('\n');
  if(header.startsWith("UPDATE ")){
    size_t n=header.substring(7).toInt();
    if(!n || n>ESP.getFreeSketchSpace() || !Update.begin(n)) return false;
    status("Updating firmware");
    while(n){
      size_t chunk=min(n,(size_t)4096);
      if(!readFully(client,frame,chunk) || Update.write(frame,chunk)!=chunk){
        Update.abort(); return false;
      }
      n-=chunk;
    }
    if(!Update.end()){Update.abort();return false;}
    client.print("OK\n");
    delay(500);
    ESP.restart();
  }
  if(header!="FRAME"){Serial.println("ERROR header");return false;}
  if(!readFully(client,(uint8_t*)palette,sizeof palette) ||
     !readFully(client,frame,PIXELS)){Serial.println("ERROR pixels");return false;}
  displayFrame();
  client.print("OK\n");
  delay(80);
  Serial.printf("FRAME %lu\n",millis());
  return true;
}
void setup(){
  Serial.begin(115200);
  Serial.setTimeout(1000);
  lcd.init();
  lcd.setRotation(3);
  lcd.invertDisplay(false);
  lcd.setTextSize(2);
  pinMode(21,OUTPUT);
  digitalWrite(21,HIGH);
  prefs.begin("forge",false);
  ssid=prefs.getString("ssid","");
  password=prefs.getString("password","");
  key=prefs.getString("key","");
  if(!key.length()){status("USB setup");return;}
  status("Joining Wi-Fi");
  frame=(uint8_t*)malloc(PIXELS);
  if(!frame){status("Memory error");delay(5000);ESP.restart();}
  WiFi.persistent(false);
  WiFi.setHostname("forge-mini");
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(ssid.c_str(),password.c_str());
  retryWifi=millis()+20000;
  nextPoll=millis()+3000; // Leave a short USB provisioning window on startup.
}
void loop(){
  if(Serial.available()) provision();
  delay(20);
  if(!key.length()) return;
  uint32_t now=millis();
  bool connected=WiFi.status()==WL_CONNECTED;
  if(!online || now-lastFrame>45000) status(connected?"Connecting to Core":"Joining Wi-Fi");
  if(!connected){
    if((int32_t)(now-retryWifi)>=0){
      Serial.printf("WIFI status %d\n",WiFi.status());
      WiFi.reconnect();
      retryWifi=now+20000;
    }
    return;
  }
  if((int32_t)(now-nextPoll)<0) return;
  Serial.println("WIFI connected");
  if(receiveFrame()) failures=0;
  else failures++;
  nextPoll=millis()+(failures?5000:14000);
}
