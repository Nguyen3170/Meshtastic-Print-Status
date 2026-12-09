import json
import paho.mqtt.client as mqtt
import ssl
import meshtastic
import meshtastic.serial_interface

with open("config.json", "r") as f:
    config = json.load(f)
PRINTER_IP = config["PRINTER_IP"]
ACCESS_CODE = config["ACCESS_CODE"]
SERIAL = config["SERIAL"]

last_state = None
last_percent = None
seen_hms = set()
mesh = meshtastic.serial_interface.SerialInterface(devPath="/dev/ttyUSB0")
def send_alert(text):
    print(text)
    packet = mesh.sendText(text, channelIndex=1)
    print(f"A1| Sent packet: {packet.id}")

def on_connect(client, userdata, flags, reason_code, properties):
    print("Connected with result code " + str(reason_code))
    client.subscribe(f"device/{SERIAL}/report")

def on_message(client, userdata, msg):
    global last_state, last_percent
    payload = json.loads(msg.payload.decode())
    data = payload.get("print", {})
    gcode_state = data.get("gcode_state")
    mc_percent = data.get("mc_percent")
    layer_num = data.get("layer_num")
    hms = data.get("hms", [])
    print_error = data.get("print_error")

    if gcode_state == "RUNNING" and gcode_state != last_state:
        if last_state == "PAUSE":
            send_alert("A1| Print resumed")
        else:
            send_alert("A1| Print started")
    if mc_percent is not None and mc_percent > 0 and mc_percent % 5 == 0 and mc_percent != last_percent:
        send_alert(f"A1| {mc_percent}%")
    if gcode_state == "FINISH" and gcode_state != last_state:
        send_alert("A1| Print finished")
    if gcode_state == "FAILED" and gcode_state != last_state:
        if print_error == 0 or print_error is None:
            send_alert("A1| Print cancelled")
        else:
            send_alert(f"A1| Print failed: error {print_error} at layer {layer_num}")
    if gcode_state == "PAUSE" and gcode_state != last_state:
        send_alert("A1| Print paused")
    if gcode_state is not None:
        last_state = gcode_state
    if mc_percent is not None:
        last_percent = mc_percent

    for item in hms:
        key = (item["attr"], item["code"])
        if key not in seen_hms:
            seen_hms.add(key)
            send_alert(f"A1| Alert| attr: {item['attr']}| code: {item['code']}")

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id = "print_status")
client.username_pw_set(username="bblp", password=ACCESS_CODE)
client.tls_set(cert_reqs=ssl.CERT_NONE)
client.tls_insecure_set(True)
client.on_connect = on_connect
client.on_message = on_message
client.connect(PRINTER_IP, 8883, 60)
client.loop_forever()
