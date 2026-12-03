# transitIBISInterface

transitIBISInterface connects a **VisualCounter automatic passenger counter (APC)** to the vehicle's on-board network using **IBIS-IP / VDV 301**, the standard used on buses, trams and trains for communication between on-board devices.

It runs as a background service on the counter itself. Once it is running, any IBIS-IP client on the vehicle network (for example the on-board computer) can:

- **find the counter automatically**, without configuring its IP address;
- **read the passenger counts** of its door, split by passenger class (adults, children, bikes, wheelchairs, prams);
- **start and stop counting** at each stop;
- **subscribe** to receive the counts and the counting state automatically when they change;
- **read the device information and status** (name, manufacturer, serial number, software versions, health).

In the other direction, the counter uses what the vehicle publishes on the network:

- the **time** (IBIS-IP TimeService), to keep its clock and the counting sensor's clock in sync;
- the **GNSS position** (GNSSLocationService);
- the **journey data** (CustomerInformationService): vehicle, trip, line, current stop, destination and doors.

Optionally, after each stop it can **upload a counting report** (VDV 457-3 / BGS format) to a server over SFTP.

### Supported standards and versions

| Service | Standard | Role of the counter | Version |
|---|---|---|---|
| PassengerCountingService | VDV 301-2-8 | Provides it | V2.1 (default) or V1.0, set with `vdv.pcs_version` |
| DeviceManagementService | VDV 301-2-0 | Provides it | V2.2 (default) or V2.4, set with `vdv.dms_version` |
| CustomerInformationService | VDV 301-2-3 | Uses it (reads the vehicle's journey data) | V2.3 (default), V2.2 or V2.0, set with `cis.version` |
| TimeService | VDV 301-2-10 | Uses it (clock synchronisation) | V1.0 |
| GNSSLocationService | VDV 301-2-5 | Uses it (vehicle position, UDP multicast) | V1.0 (the only version published) |
| Common data structures and enumerations | VDV 301-2-1 | Used by the services above (GNSSLocationService uses common V1.0) | IBIS-IP common V2.2 |
| Common conventions (discovery, subscriptions) | VDV 301-2 | Used by all of the above | — |

## Contents

- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Installation](#installation)
- [Configuration](#configuration)
- [Configuration page](#configuration-page)
- [Starting, stopping and checking the service](#starting-stopping-and-checking-the-service)
- [Finding the counter on the network](#finding-the-counter-on-the-network)
- [PassengerCountingService](#passengercountingservice)
- [DeviceManagementService](#devicemanagementservice)
- [Versions](#versions)
- [Subscriptions](#subscriptions)
- [Services used from the vehicle](#services-used-from-the-vehicle)
- [Counting report upload (SFTP)](#counting-report-upload-sftp)
- [Logs](#logs)
- [Troubleshooting](#troubleshooting)

## How it works

```
             Vehicle network (Ethernet, IBIS-IP)
 ┌──────────────────────────────────────────────────────────┐
 │                                                          │
 │  On-board computer / IBIS-IP clients                     │
 │     │  HTTP requests and subscriptions (port 8080)       │
 │     ▼                                                    │
 │  ┌────────────────────────────┐   TimeService (SNTP)     │
 │  │ APC with                   │◄─ GNSS position          │
 │  │ transitIBISInterface       │◄─ CustomerInformation-   │
 │  └─────────────┬──────────────┘   Service (journey data) │
 │                │ local TCP                               │
 │          Counting sensor (core)                          │
 └──────────────────────────────────────────────────────────┘
```

- Each counter covers **one door**. A vehicle with several doors has one counter per door, and each one runs its own transitIBISInterface.
- transitIBISInterface talks to the counting sensor software (the "counting core") on the same device. It does not count by itself: it publishes what the sensor counts.
- All messages are XML over HTTP, as defined by VDV 301. Discovery uses mDNS / DNS-SD (the same mechanism printers and media players use to announce themselves).

## Requirements

On the counter:

- A VisualCounter APC running Linux, with the counting core running on the device.
- A wired network interface `eth0` with a fixed IPv4 address on the vehicle network.
- Python 2.7 with the `zeroconf` package, and PyInstaller to build the executable.
- Optional: `xmlschema`, to check every response against the VDV 301 schemas (mismatches are only logged).
- Optional, for report upload: `sshpass` and an `sftp` client.

On the vehicle network:

- Multicast traffic allowed (mDNS on `224.0.0.251:5353`; GNSS on the configured group, `224.85.85.85:6004` by default).
- TCP port 8080 (or the configured port) reachable on the counter.

## Installation

1. Copy the project folder to the counter.
2. Choose the configuration for your vehicle (see [Configuration](#configuration)) and copy both files to:
   ```
   /home/transitIBISInterface/Config/app_config.json
   /home/transitIBISInterface/Config/pcs_config.json
   ```
   Ready-made examples are in `Config/Project configurations/<project>/`.
3. Build the executable from the project folder:
   ```
   python createExe.py
   ```
   This stops the service if it is running and creates the single executable `/home/transitIBISInterface/transitIBISInterface`.
4. Install the service (once):
   ```
   cp system_service/transitIBISInterface.service /etc/systemd/system/
   systemctl daemon-reload
   systemctl enable transitIBISInterface.service
   systemctl start transitIBISInterface.service
   ```

The service starts automatically at boot, after the network and the counting service, and restarts by itself 10 seconds after any failure.

The configuration files are read at start-up, so after changing them restart the service. The executable does not need to be rebuilt.

## Configuration

There are two files. The same pair of files can be copied to every counter of a vehicle: each counter finds its own door in `pcs_config.json`.

Both files can be edited by hand, as described below, or from the [configuration page](#configuration-page) in a browser.

### pcs_config.json: which door this counter is

Lists every door of the vehicle. Each counter recognises its own entry by the **last number of its IP address** (`ip_forth_octet`).

```json
{
  "PCS_CONFIG_VERSION": "1.0",
  "PCS": {
    "PCS01_D1": { "ip_forth_octet": 55, "door_number": 1, "door_id": "1", "profile": "wide_door" },
    "PCS01_D2": { "ip_forth_octet": 56, "door_number": 2, "door_id": "2", "profile": "wide_door" }
  }
}
```

| Field | Meaning |
|---|---|
| Entry name (`PCS01_D1`) | Name of the counter. It is also its network host name (`PCS01_D1.local.`). |
| `ip_forth_octet` | Last number of the counter's IP address. A counter at `192.168.4.55` uses the entry with `55`. |
| `door_number` | Door number, published as the device ID. |
| `door_id` | Door identifier sent in every counting message (`DoorID`). If it is missing, `door_number` is used. |
| `profile` | Sensor profile of the door. Informative. |

If no entry matches the counter's IP address, the service does not count and logs `Door not found for IP …`. Only the [configuration page](#configuration-page) runs, so the door can be added from it.

### app_config.json: how the service behaves

```json
{
  "APP_CONFIG_VERSION": "00.00",
  "project_name": "My Project APC PCS",
  "log_level": 4,

  "counting_approach": "per_stop_reset",

  "subscription": {
    "notification_trigger": "door_close",
    "notification_interval_secs": 5
  },

  "ibis_ip": {
    "http_port": 8080,
    "device_name": "APC",
    "manufacturer": "VisualCounter",
    "device_class": "APC",
    "web_interface_address": "",
    "gnss_multicast": "224.85.85.85",
    "gnss_port": 6004,
    "sntp_override": ""
  },

  "vdv": {
    "pcs_version": "2.1",
    "dms_version": "2.2",
    "object_classes": ["Adult", "Child", "Bike", "WheelChair", "Pram"]
  },

  "time_sync": {
    "enabled": true,
    "poll_secs": 1024
  },

  "gnss": {
    "enabled": true
  },

  "cis": {
    "enabled": true,
    "version": "2.3",
    "mode": "subscribe",
    "poll_secs": 5,
    "resubscribe_secs": 60,
    "language": ""
  },

  "ftp_upload": {
    "enabled": false,
    "url": "",
    "port": 22,
    "user": "",
    "pwd": "",
    "dest_path": "/logs",
    "timeout_secs": 30,
    "delay_secs": 1
  }
}
```

**General**

| Field | Meaning |
|---|---|
| `project_name` | Shown in the first line of the log. |
| `log_level` | Amount of detail in the log: `0` nothing, `1` critical, `2` errors, `3` warnings, `4` information (recommended), `5` debug, `6` and `7` extra debug. |
| `counting_approach` | How counts are published. See [Counting approaches](#counting-approaches). Values: `per_stop_reset` (default) or `cumulative`. |

**subscription**: when subscribers receive new counts. See [Subscriptions](#subscriptions).

| Field | Meaning |
|---|---|
| `notification_trigger` | `door_close` (when the door closes), `increment` (whenever a count changes), `leaving_stop` (when the vehicle's current stop changes) or `interval` (every period, default). |
| `notification_interval_secs` | How often the trigger is checked, in seconds. With `interval`, it is the notification period. Default 5. |

**ibis_ip**

| Field | Meaning |
|---|---|
| `http_port` | TCP port of the IBIS-IP services. Default 8080. |
| `device_name`, `manufacturer`, `device_class`, `web_interface_address` | Values returned by DeviceManagementService. |
| `gnss_multicast`, `gnss_port` | Multicast group and port where the vehicle publishes the GNSS position. |
| `sntp_override` | Leave empty to find the vehicle's TimeService automatically. To use a fixed time server instead, write `address:port`, for example `192.168.16.91:123`. |

**vdv** (optional block): VDV 301 settings of the services the counter provides.

| Field | Meaning |
|---|---|
| `pcs_version` | Version of PassengerCountingService: `2.1` (default) or `1.0`. See [Versions](#versions). A configuration without it but with the old `vdv_version` key uses that value. |
| `dms_version` | Version of DeviceManagementService: `2.2` (default) or `2.4`. See [Versions](#versions). |
| `object_classes` | The VDV `ObjectClass` values sent, as a list. See [Object classes](#object-classes). Missing: the five shown above, which are the defaults. |

**time_sync** (optional block; the values shown are the defaults)

| Field | Meaning |
|---|---|
| `enabled` | `false`: the clock is not synchronised from the vehicle. |
| `poll_secs` | How often the clock is synchronised, in seconds (16 to 86400), unless the server gives its own interval. See [Time](#time-timeservice). |

**gnss** (optional block)

| Field | Meaning |
|---|---|
| `enabled` | `false`: the GNSS position is not received. Default `true`. |

**cis** (optional block; the values shown are the defaults)

| Field | Meaning |
|---|---|
| `enabled` | `false`: no journey data is read, and reports carry no stop or trip. `notification_trigger` = `leaving_stop` needs it. |
| `version` | Version of the vehicle's CIS: `2.3` (default), `2.2` or `2.0`. Fields newer than it are not read. See [Versions](#versions). |
| `language` | Language of the texts read from the CIS, as a code (`it`, `en`, `de-CH`…). Empty: the CIS's `DefaultLanguage`. |
| `mode` | `subscribe`: subscribe to the vehicle's journey data and receive every change (falls back to periodic requests if the subscription is refused). `poll`: only request the data periodically. |
| `poll_secs` | Only in `poll` mode: period of the requests, in seconds. |
| `resubscribe_secs` | Only in `subscribe` mode: how often the subscription is renewed, in seconds, and how often `GetAllData` is requested and the subscription retried while the CIS does not accept it. |

**ftp_upload**: see [Counting report upload](#counting-report-upload-sftp).

**config_web** (optional block): the [configuration page](#configuration-page).

| Field | Meaning |
|---|---|
| `enabled` | `false` turns the page off. Default `true`. It can only be turned on again by editing the file. |
| `port` | TCP port of the page. Default 8081. It must be different from `ibis_ip.http_port`. |
| `user` | User name to open the page. Default `admin`. |
| `password_hash` | The page's password, stored as a hash. Set it from the page; do not write it by hand. |

## Configuration page

The counter serves a web page to view and change both configuration files:

```
http://<counter IP>:8081/
```

The browser asks for a user and a password. Until a password is set the login is `admin` / `admin`, and the page shows a warning until you change it in the **Access** tab.

| Tab | What it changes |
|---|---|
| Settings | General values, counting and subscriptions, IBIS-IP device data, SFTP upload. |
| VDV | Version of each service, the object classes sent, and the vehicle services used: TimeService, GNSS and CustomerInformationService (each can be turned off). |
| Doors | The doors of `pcs_config.json`: add, remove or change them. |
| Access | Port and user of the page, and its password. |
| Advanced (JSON) | Both files as text, for values the form does not show. Press **Apply to form**, then save. |

How saving works:

- **Save and restart** checks every value first. If any is wrong, nothing is saved, the wrong values are marked in red, and each tab shows how many it has.
- When everything is correct, both files are written, the previous versions are kept as `app_config.json.bak` and `pcs_config.json.bak`, and the service restarts. Counting stops for about 15 seconds; the page reloads by itself when the service is back.
- Values that only accept certain options (device class, notification trigger, CIS mode, log level, versions…) are chosen from a list.
- Fields that do not apply are hidden and not checked: the TimeService, GNSS and CIS fields while that service is off, the CIS poll interval in `subscribe` mode and the subscription renewal in `poll` mode. A hidden field keeps its value.
- Passwords are never shown. They appear as `********` and are kept unless you type a new one.
- Keys the page does not know are kept as they are.
- The log records who saved and which values changed (`ConfigWebApp --> configuration saved from <IP>, changed: …`), without the values.
- **Restart service** restarts the service without changing anything.

The page has no external files, so it works on a vehicle network without internet. It uses HTTP, not HTTPS: anyone on the vehicle network can see the traffic. Keep the page on the vehicle network, or turn it off with `config_web.enabled` = `false`.

## Starting, stopping and checking the service

```
systemctl start transitIBISInterface.service
systemctl stop transitIBISInterface.service
systemctl restart transitIBISInterface.service
systemctl status transitIBISInterface.service
```

A correct start ends with this line in the log:

```
INFO … Main --> PCS initialized correctly
```

At start-up the service also writes `/root/versions_<serial number>.json` with the serial number and the software, firmware and algorithm versions of the counter.

To check from another computer on the same network that the counter answers:

```
curl http://<counter IP>:8080/DeviceManagementService/GetDeviceInformation
curl http://<counter IP>:8080/PassengerCountingService/GetAllData
```

## Finding the counter on the network

At start-up the counter announces two services on the vehicle network with mDNS / DNS-SD:

| Announced name | Type | Port |
|---|---|---|
| `PassengerCountingService` | `_ibisip_http._tcp.local.` | `http_port` (8080) |
| `DeviceManagementService` | `_ibisip_http._tcp.local.` | `http_port` (8080) |

- The host name is the entry name from `pcs_config.json`, for example `PCS01_D1.local.`.
- The TXT record carries `version=2.1`.
- Any IBIS-IP client browsing `_ibisip_http._tcp` finds the counter with its IP address and port. No address needs to be configured on the client.

Every operation is available at:

```
http://<counter IP>:<http_port>/<Service>/<Operation>
```

Requests and responses are XML (`Content-Type: text/xml`), with the element names of VDV 301 and no XML namespace. Use the HTTP method shown for each operation in the tables below.

## PassengerCountingService

The passenger counting service of VDV 301-2-8.

### Operations

| Operation | Method | What it does |
|---|---|---|
| `GetAllData` | GET | Returns the counts of the door. See [Counting approaches](#counting-approaches) for which counts. |
| `StartCounting` | POST | Starts counting. With `per_stop_reset` it first resets the sensor's counters to zero; with `cumulative` the counters keep their values. Answers `DataAccepted`. |
| `StopCounting` | POST | Stops counting. Answers `DataAccepted`. |
| `RetrieveSpecificDoorData` | POST, with `DoorID` | Returns the counts of the current stop, like `GetAllData`. Only with `per_stop_reset`. |
| `SetCounterData` | POST, with `DoorSetList` | Sets the counts of the given classes, usually back to zero after reading them; what is counted afterwards is added to them. Only with `per_stop_reset`. |
| `GetCountingState` | GET or POST | Returns whether the door is counting. Not offered with version 1.0. |
| `SubscribeAllData` / `UnsubscribeAllData` | POST | Subscribe to the counts. |
| `SubscribeCountingState` / `UnsubscribeCountingState` | POST | Subscribe to the counting state. Not offered with version 1.0. |

`StartCounting` is refused (`DataAccepted` = `false`, with an error text) if counting is already running or the sensor does not answer. `StopCounting` is refused if counting is not running.

Unknown operations return HTTP 404.

### What a count contains

Every counting response contains, for the counter's door:

| Element | Content |
|---|---|
| `TimeStamp` | Date and time of the data, with time zone. |
| `DoorID` | Door identifier from `pcs_config.json`. |
| `Count`, one per class | `ObjectClass`, `In` (boardings), `Out` (alightings) and `CountQuality`. |
| `State` | `OpenState`: `SingleDoorOpen` or `SingleDoorClosed`. `OperationState`: `Normal`. |

By default these five classes are sent, in this order:

| ObjectClass | What is counted |
|---|---|
| `Adult` | Adults, plus any person the sensor could not classify. |
| `Child` | Children. |
| `Bike` | Bicycles. |
| `WheelChair` | Wheelchairs. |
| `Pram` | Prams and pushchairs. |

Following VDV 301, the number of **persons** is `Adult` + `Child`. `Bike`, `WheelChair` and `Pram` count the object, not the person with it.

#### Object classes

`vdv.object_classes` in `app_config.json`, or the **VDV** tab of the [configuration page](#configuration-page), says which of these VDV `ObjectClass` values are sent. They are always sent in the order of the table, whatever the order of the list. Each one carries the counts of a fixed sensor class:

| ObjectClass | Counts from the sensor class |
|---|---|
| `Adult` | `Adult` + `Unknown` (persons the sensor could not classify) |
| `Child` | `Kid` |
| `Bike` | `Bicycle` |
| `WheelChair` | `WheelChair` |
| `Pram` | `BabyBuggy` |

For example, to send persons only:

```json
"object_classes": ["Adult", "Child"]
```

The VDV enumeration also has `Unidentified` and `Other`; the counter does not send them, and a list that names them is refused by the page. The first form of this setting, an object such as `{"Adult": ["Adult", "Unknown"], …}`, is still read: its `ObjectClass` names are taken as the list.

`CountQuality` is `Regular` while the sensor works, and `Defect` if the counting core is not running.

Example `GetAllData` response:

```xml
<PassengerCountingService.GetAllDataResponse xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <AllData>
    <TimeStamp><Value>2026-12-10T08:15:30+01:00</Value></TimeStamp>
    <CountingData>
      <DoorID><Value>1</Value></DoorID>
      <Count>
        <ObjectClass>Adult</ObjectClass>
        <In><Value>12</Value></In>
        <Out><Value>7</Value></Out>
        <CountQuality>Regular</CountQuality>
      </Count>
      <!-- Child, Bike, WheelChair and Pram follow with the same structure -->
      <State>
        <OpenState><Value>SingleDoorClosed</Value></OpenState>
        <OperationState><Value>Normal</Value></OperationState>
      </State>
    </CountingData>
  </AllData>
</PassengerCountingService.GetAllDataResponse>
```

### Counting approaches

Set with `counting_approach` in `app_config.json`.

**`per_stop_reset`** (default): each stop is counted from zero.

1. At the stop, the client sends `StartCounting`. The counters are reset to zero and counting starts.
2. While the doors are open, the sensor accumulates boardings and alightings.
3. When the doors close, the client sends `StopCounting`.
4. The client reads the counts of that stop, in any of these ways: `GetAllData`, the `AllData` subscription, or `RetrieveSpecificDoorData` with the `DoorID`.

All three return the same counts: those of the current stop. VDV 301-2-8 also lets the client set the counters with `SetCounterData` after reading them (for example back to zero); the next `StartCounting` starts from zero again anyway.

**`cumulative`**: the client only reads.

- `GetAllData` and the `AllData` subscription return the sensor's live counts, which keep growing from stop to stop.
- `StartCounting` does not reset them, and neither does a restart: the counting core keeps them in `/home/transitCore/conifg/gctransit.json`. They only go back to zero when the counting core is told to reset them (its reset command, or the reset on door close when the core's `door_notify` is enabled). As VDV 301-2-8 says for this approach, clients must expect the values to keep growing and to overrun.
- `RetrieveSpecificDoorData` and `SetCounterData` are not available.

### Counting state

`GetCountingState` and the `CountingState` subscription report one of: `Started`, `Stopped`, `StartRequested` or `StopRequested`. The state changes with `StartCounting` and `StopCounting`.

## DeviceManagementService

The device management service of VDV 301-2-0. Every operation can be called with GET, or with POST and an empty body.

| Operation | Returns |
|---|---|
| `GetDeviceInformation` | Device name, manufacturer, serial number, device class, web interface address and data versions (Software, Firmware, Algorithm). |
| `GetDeviceConfiguration` | Device ID (the door number). |
| `GetDeviceStatus` | `running`, or `defective` if the counting core is not running. |
| `GetDeviceErrorMessages` | Error message list (empty). |
| `GetServiceInformation` | Services offered (PassengerCountingService and DeviceManagementService) with their version. |
| `GetServiceStatus` | State of each service. |

Each of these topics can also be subscribed to with `Subscribe<Topic>` / `Unsubscribe<Topic>`, for example `SubscribeDeviceStatus`. Device status and service status subscribers are notified when the device changes between `running` and `defective`.

## Versions

The version of each service is chosen in the **VDV** tab of the [configuration page](#configuration-page) or in `app_config.json`. Only versions published by VDV whose differences are documented are offered. The version of the services the counter provides is announced as `IBIS-IP-Version` in DeviceManagementService (`ServiceInformation`) and in the network announcement.

| Service | Version | What changes (from the version history of each VDV document) |
|---|---|---|
| PassengerCountingService (`vdv.pcs_version`) | 2.1 (default) | `GetCountingState`, `SubscribeCountingState` and `UnsubscribeCountingState` are offered (optional operations added in 2.1). |
| | 1.0 | Those three operations are not offered (HTTP 404). Counting is otherwise the same. |
| DeviceManagementService (`vdv.dms_version`) | 2.2 (default) | The operations listed below. |
| | 2.4 | Same operations. Version 2.4 made the error messages of `GetDeviceErrorMessages` optional (2.2 asked for 10); the counter already sends none. |
| CustomerInformationService (`cis.version`) | 2.3 (default) | Every field in the table of [Journey data](#journey-data-customerinformationservice). |
| | 2.2 | Without the 2.3 fields: `ArrivalExpected`, `DepartureExpected`, `AdditionalInformation1`…`9`, `RunNumber` (display and trip), `AdditionalTextMessage1`…`9`, `PatternNumber`, `PathDestinationNumber`. |
| | 2.0 | Also without the 2.2 fields: `LineCode`, `TripState`, `MyOwnVehicleMode`, `ConnectionMode` (the connection mode comes from `TransportMode`) and the subscription `Heartbeat`. Of several display contents, the first is used. |

TimeService (VDV 301-2-10) and GNSSLocationService (VDV 301-2-5) have only version 1.0, and the common structures used are V2.2 (VDV 301-2-1). The page lists them but they cannot be changed.

## Subscriptions

Instead of asking repeatedly, a client can subscribe and receive the data when it changes. All subscriptions use the same request body:

```xml
<PassengerCountingService.SubscribeAllDataRequest>
  <Client-IP-Address><Value>192.168.4.10</Value></Client-IP-Address>
  <ReplyPort><Value>8765</Value></ReplyPort>
  <ReplyPath><Value>/PassengerCountingService/AllData</Value></ReplyPath>
</PassengerCountingService.SubscribeAllDataRequest>
```

- The response carries `Active` = `true` when the subscription is accepted.
- Half a second later, the subscriber receives the current data.
- After that, the counter sends an HTTP POST to `http://<Client-IP-Address>:<ReplyPort><ReplyPath>`, with the same XML as the corresponding `Get…` operation, every time there is something new:
  - `AllData`: according to `notification_trigger` (door close, count change, stop change or fixed interval);
  - `CountingState`: when the counting state changes;
  - `DeviceStatus` and `ServiceStatus`: when the device status changes.
- Subscribing again with the same address, port and path does not create a duplicate.
- To end a subscription, send the same body to the matching `Unsubscribe…` operation.

Subscriptions are kept in memory. After a restart of the counter, clients must subscribe again; renewing the subscription periodically (for example every minute) covers this automatically.

## Services used from the vehicle

transitIBISInterface also acts as a client of three services that the vehicle provides. All of them are found automatically and none is required: without them the counter keeps counting and answering.

### Time (TimeService)

- The counter looks for a `TimeService` announced as `_ibisip_udp._udp.local.`. It uses the SNTP server given in the TXT key `sntp-server` (or `sntp-host`), or else the announced address and port.
- It sets the clock of the service and of the counting sensor, so that counting timestamps match the vehicle's time.
- It synchronises on discovery and then every `time_sync.poll_secs` (1024 s, about 17 minutes, by default).
- The interval is sent in the SNTP `Poll` field, an exponent of two rounded down: 1024 s is sent as 10. A server normally copies that value into its reply, and then `poll_secs` is used. If the server answers with a different value between 4 (16 s) and 17 (about 36 hours), the counter uses the server's interval until it changes. Any other value is ignored. This goes beyond RFC 4330, where the client ignores the field.
- The log shows both values after each synchronisation (`POLL sent 10, received 10`), and a line when the interval changes (`synchronising every 64 s instead of 1024 s`).
- To use a fixed time server instead of discovery, set `sntp_override` in `app_config.json`. To turn synchronisation off, set `time_sync.enabled` = `false`.

### GNSS position

- The counter listens to `GNSSLocationService` data on the multicast group and port configured in `app_config.json` (`224.85.85.85:6004` by default). Nothing has to be requested or subscribed.
- It reads latitude, longitude, speed over ground and number of satellites, and logs every change of position.
- To turn it off, set `gnss.enabled` = `false`.

### Journey data (CustomerInformationService)

The CustomerInformationService (CIS, VDV 301-2-3) is the passenger information service of the vehicle, usually provided by the on-board computer.

- The counter looks for a service named `CustomerInformationService` announced as `_ibisip_http._tcp.local.` and takes its address and port from the announcement.
- In `subscribe` mode it sends `SubscribeAllData` with its own address and the reply path `/CustomerInformationService/AllData` on `http_port`, and receives every change from then on. It renews the subscription every `resubscribe_secs`.
- If the CIS refuses or does not support subscriptions, or the subscription is lost, the counter requests `GetAllData` every `poll_secs` and keeps trying to subscribe. The reason is logged, including the CIS's `OperationErrorMessage` when it sends one; the `Heartbeat` the CIS announces is logged when the subscription starts.
- A response or notification carrying `OperationErrorMessage` instead of `AllData` is rejected and the last journey data is kept.
- If the CIS disappears from the network, the journey data is cleared until it comes back.

Data read from `AllData` (VDV 301-2-3 table 3 and the IBIS-IP common structures up to V2.3). Set `cis.version` to the version of the vehicle's CIS: fields newer than that version are not read, even if the CIS sends them (see [Versions](#versions)).

| Group | Fields |
|---|---|
| Vehicle | `TimeStamp`, `VehicleRef`, `DefaultLanguage` |
| Trip (first `TripInformation`) | `TripRef`, `LocationState`, `TimetableDelay`, `AdditionalTextMessage`, `AdditionalTextMessage1`…`9`, `AdditionalAnnouncement`, `RouteDirection`, `RunNumber`, `PatternNumber`, `PathDestinationNumber` |
| Next trip (second `TripInformation`, if sent) | `TripRef` |
| Current stop | `CurrentStopIndex`, and for that stop: `StopRef`, `StopName`, `StopAlternativeName`, `Platform`, `StopAnnouncement`, `ArrivalScheduled`, `ArrivalExpected`, `DepartureScheduled`, `DepartureExpected`, `RecordedArrivalTime`, `DistanceToNextStop`, `FareZone` |
| Display content of the current stop | `DisplayContentRef`; line `LineRef`, `LineName`, `LineShortName`, `LineNumber`, `LineCode`; destination `DestinationRef`, `DestinationName`, `DestinationShortName`; `ViaPoint` names; `AdditionalInformation`, `AdditionalInformation1`…`9`; `RunNumber` |
| Connections of the current stop | per `Connection`: `ConnectionType`, mode (`ConnectionMode` or `TransportMode`), line, destination, `Platform`, departure time (`ExpectedDepartureTime`, else `ScheduledDepartureTime`), `ConnectionState` |
| Vehicle state | `RouteDeviation`, `DoorState`, `InPanic`, `VehicleStopRequested`, `ExitSide`, `MovingDirectionForward`, `VehicleMode`, `MyOwnVehicleMode`, `SpeakerActive`, `StopInformationActive`, `TripState` |
| Global display content (`GlobalDisplayContent`) | `LineRef`, `LineName`, `DestinationName` |

How the fields are chosen:

- The current stop is the `StopPoint` of the **current trip** (the first `TripInformation`) whose `StopIndex` equals `CurrentStopIndex`.
- If the current stop has no line, the first line of the current trip is used. `GlobalDisplayContent` is never used for this; it is reported apart.
- When a stop (or `GlobalDisplayContent`) has several display contents, one per display type, the one without `DisplayContentRef` is used, as VDV 301-2-1 asks of a device without its own display configuration; if all of them have one, the first is used. With `cis.version` = `2.0` the first one is always used.
- Texts sent in several languages (stop, line, destination, via point names, announcements…) are taken in the language set in `cis.language`, or else in the CIS's `DefaultLanguage`; if a text is not available in that language, the first one is used. A destination sent on several lines is reported by its first line.
- Inline formatting inside texts (`<b>`, `<icon>`… from VDV 301-2-1) is removed and its content kept: `Westend <icon type="P+R">[P+R]</icon>` is read as `Westend [P+R]`.
- The numbered texts `AdditionalInformation1`…`9` and `AdditionalTextMessage1`…`9` are reported as `n: text`, for example `1: Barrier-free | 3: Last trip`.
- `VehicleMode` (deprecated since VDV 301 V2.2) and `MyOwnVehicleMode` are both read. `MyOwnVehicleMode` is shown as `<main mode>/<submode>`, for example `TramSubmode/cityTram`.
- All fields are optional: a field the CIS does not send is simply empty.
- Every change is written to the log at INFO, grouped as in the table above. `TimeStamp` is not logged because it changes with every message.

The vehicle, trip, stop and destination are included in the counting report (see below). With `notification_trigger` = `leaving_stop`, a change of current stop triggers the `AllData` notification.

The counter uses `SubscribeAllData` and `GetAllData` only. A CIS has to offer `AllData` for the journey data to be read; the partial operations (`GetCurrentStopPoint`, `GetTripData`, `GetVehicleData`…) are not used.

## Counting report upload (SFTP)

When `ftp_upload.enabled` is `true`, every `RetrieveSpecificDoorData` also creates a counting report and uploads it by SFTP.

- Format: VDV 457-3 / BGS passenger counting message (`PassengerCountingServiceBGS_457-3.GetAllDataResponse`).
- Content: trip (`ServiceJourneyID`), destination, vehicle (`VehicleID`), stop (`StopRef`), time of the event, `DoorID`, door state and the `Adult` and `Child` boardings and alightings.
- File name: `PassengerCountingService_YYYY-MM-DD_HH-MM-SS.xml`, uploaded to `dest_path` on the server.

| Field | Meaning |
|---|---|
| `enabled` | `true` to upload reports. |
| `url`, `port` | SFTP server address and port (22 by default). |
| `user`, `pwd` | Credentials on the SFTP server. |
| `dest_path` | Folder on the server. |

Trip, vehicle and stop are only filled when the journey data is available from the CIS. A failed upload is logged and does not affect counting.

## Logs

- File: `/var/log/transit_ibis_if.log`, rotated at 1 MB, keeping 5 old files.
- Every line has the level, the date and time, the component and the message:
  ```
  INFO 10-12-2026 08:15:31.000000 PassengerCountingService --> StartCounting accepted=True
  INFO 10-12-2026 08:15:42.000000 CisConsumerTask --> Stop (notification): CurrentStopIndex=2, StopRef=L1-CHI, StopName=Chiaiano
  ```
- The detail is set with `log_level`. With level 4 the log shows start-up, discovered services, every request, subscriptions, counting results, time synchronisation and changes in the journey data. Level 5 and above add debug messages, such as each routine notification received from the CIS.
- Repeated failures of the same kind (for example, the CIS not answering) are logged once, and their recovery is logged too.

## Troubleshooting

| Symptom | What to check |
|---|---|
| The counter does not count; log says `Door not found for IP …` | The counter's IP address ends in a number that is not in `pcs_config.json` (`ip_forth_octet`). Add the door from the [configuration page](#configuration-page). |
| The log says `appconfig file no exists` or `pcsconfig file no exists` | The configuration files are not in `/home/transitIBISInterface/Config/`. |
| Clients cannot find the counter | Counter and client must be on the same network segment, with multicast (mDNS, `224.0.0.251:5353`) allowed. Check the announcement lines `IbisDiscovery --> announced …` in the log. |
| `GetDeviceStatus` says `defective`, counts have `CountQuality` = `Defect` | The counting core is not running on the counter. |
| `StartCounting` returns `DataAccepted` = `false` | Counting was already running, or the counting core did not answer. Send `StopCounting` first. |
| `GetAllData` always returns zeros | With `per_stop_reset`, each `StartCounting` sets the counts back to zero, and so does a `SetCounterData` with zeros. Check that the doors were opened between `StartCounting` and the reading. |
| `RetrieveSpecificDoorData` or `SetCounterData` return 404 | They only exist with `counting_approach` = `per_stop_reset`. |
| Subscribers receive nothing | The client's `Client-IP-Address`, `ReplyPort` and `ReplyPath` must be reachable from the counter. Failed deliveries are logged as `notification to … failed`. |
| The configuration page does not open | Check the log for `ConfigWebTask --> configuration page on port …`, or `cannot open port` if another program uses it. Check `config_web.port` and `config_web.enabled`. |
| The clock is not synchronised | No `TimeService` announced on the network and no `sntp_override` set. Look for `TimeSyncTask --> clock synced from …` in the log. |
| No journey data in the reports | No CustomerInformationService on the network, or it does not answer. Look for `CisConsumerTask --> found at …` in the log. |
