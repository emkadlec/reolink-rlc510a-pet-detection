# Experimental pet detection on the Reolink RLC-510A

This project exposes an experimental dog and cat detection option on the original RLC-510A with hardware `IPC_523128M5MP`.

For legal and redistribution reasons, I do not provide a prebuilt modified firmware image. Download the official Reolink package for your hardware and build the modified PAK locally. You can run the included Python patcher, or, if you prefer to avoid Python, the simplest starting point is to give a local AI coding assistant the [copy-and-paste prompt](#reproduce-the-modification-with-ai).

**The filename matters during installation.** Use the [exact output filename tested on this camera](#exact-output-filename).

## Use at your own risk

**Modifying, installing, or using this unofficial firmware is entirely at your own risk.** A failed update can make the camera unusable or cause loss of its settings. To the fullest extent permitted by applicable law, the repository author accepts no liability for any damage, loss of data or settings, interruption of service, or other consequences arising from the use of this guide, the patcher, or the modified firmware.

## What you gain in each app

The patch enables the experimental **Pet Detection** option on the camera. Once enabled, the camera can report a distinct pet event alongside general motion. Here is how that works in each app.

| App | What you get and where the detection comes from | What we observed |
| --- | --- | --- |
| **Apple Home** | With HomeKit Secure Video (HKSV), the Apple home hub analyzes the video and can classify an event as an animal and send a notification. This classification can run independently of the camera's Pet event. | Apple Home classified two events as animals and delivered animal alerts during testing. |
| **Home Assistant** | The Reolink integration exposes the camera's pet event as a **Pet** binary sensor (`binary_sensor.…_pet`). You can see its history and use it to trigger automations. | The sensor changed to **Detected**, then **Clear**, for both events. [See the screenshots](#home-assistant-screenshots). |
| **Reolink app** | The app uses the camera's pet event for tagged recordings and phone alerts. Enable **Pet / Animal** under **Detection Type** separately in the [recording and push schedules](#enable-pet-recordings-and-push-alerts-in-the-reolink-app). | The matching clips appeared as **Motion** while Pet recording was disabled. A new Pet-tagged clip and a Reolink pet push alert after enabling the corresponding settings are still to be verified. |

[Apple's HomeKit Secure Video guide](https://support.apple.com/en-sg/guide/iphone/iph7bc5df9d9/ios) · [Home Assistant's Reolink integration](https://www.home-assistant.io/integrations/reolink/)

## Supported firmware

| Item | Required value |
| --- | --- |
| Camera model | `RLC-510A` |
| Hardware version | `IPC_523128M5MP` |
| Stock firmware | `v3.1.0.951_24022167` |
| Stock PAK | `IPC_523128M5MP.951_24022167.RLC-510A.OV05A10.5MP.REOLINK.pak` |
| Stock PAK SHA-256 | `0f11d5cae82cde34819917ba5b99b978560409089b602652eb6176f09ed61d82` |
| Modified PAK SHA-256 | `9a91a9905bc664da3ab175a71d8d4ad1bf4ae633353188cbc367f2878a4dd749` |

Check the hardware version in the camera's device information. The RLC-510A name covers several hardware revisions. `IPC_523128M5MP_V2`, `IPC_MS1NA45MP`, the RLC-520A, and all other firmware builds are outside the tested scope. The script requires the exact stock PAK hash above.

## What the patch changes

| Location | Field | Stock firmware | Modified firmware |
| --- | --- | --- | --- |
| Application filesystem → `/mnt/app/dvr.xml` | `ai_type` on the root XML element | `ai_type="7"` (`0x07`) | `ai_type="23"` (`0x17`) |

`ai_type` is a bitmask. The patch sets the `0x10` bit and preserves the existing bits (`0x07 | 0x10 = 0x17`). On the tested camera, this exposed the experimental pet detection option.

The patcher removes one redundant newline to preserve the XML's byte length. It recompresses the two LZO-compressed UBIFS blocks that hold the file at their original lengths and updates their CRC32 checksums and the outer PAK CRC32. These are the only binary changes.

## Build the modified PAK

1. Download `v3.1.0.951_24022167` for `RLC-510A` and `IPC_523128M5MP` from [Reolink's firmware downloads](https://support.reolink.com/c/rlc-510a-rlc-520a/). Extract the `.pak` from the official ZIP and keep a copy for recovery.
2. Clone or download this repository and open a terminal in its root directory. Use Python 3.11 or newer. The script uses the Python standard library and runs offline.
3. Pass the extracted PAK path to the script. The example assumes you placed it in the current directory and that `python` resolves to Python 3. On systems with a `python3` command, use `python3` instead.

   ```sh
   python patch_firmware.py "IPC_523128M5MP.951_24022167.RLC-510A.OV05A10.5MP.REOLINK.pak"
   ```

4. The script writes the verified PAK alongside your input and prints its SHA-256. To write elsewhere, pass `--output-dir` with an existing directory.

## Exact output filename

**Use this exact filename for the verified modified PAK in the Reolink manual updater. This applies to both the Python and AI workflows.**

```text
IPC_523128M5MP.952_24022167.RLC-510A.OV05A10.5MP.REOLINK.pak
```

Keep the original naming pattern and change only the `951` token in the stock filename to `952`. Preserve the hardware ID, date code, model, remaining suffix, and `.pak` extension. Upload the extracted `.pak` directly. Avoid labels such as `_pet`, `_patched`, or `_experimental` in the name submitted to the updater.

Earlier update attempts returned **“Failed to recognize the file format”** and **“the selected package is identical with the current version.”** The filename above is the one used for the successful update on the tested camera. The embedded firmware version stays `v3.1.0.951_24022167`, so the camera can still show that version after installation.

## Install and test

1. Use a wired LAN connection and stable power. Save the settings you would need to reconfigure the camera. A failed firmware update can make the camera unusable. Test this unofficial modification on a device you can afford to replace.
2. In the camera's web interface or Reolink Client, select the generated `.pak` with the [exact output filename](#exact-output-filename) in the manual firmware upgrade screen. Let the camera finish updating and restart. Follow [Reolink's manual update guide](https://support.reolink.com/articles/34817575507481-How-to-Manually-Update-Firmware-for-Reolink-Devices/) for the menu in your client.
3. Find and enable **Pet Detection** under the camera's experimental features. Follow the [Reolink app settings below](#enable-pet-recordings-and-push-alerts-in-the-reolink-app) to get pet-tagged recordings and push alerts.
4. Test with a real dog or cat in view and note the event time. In Home Assistant, open the Reolink device and compare the history of the **Pet** and **Motion** binary sensors. Look for a **Pet** detection and clear transition around that event. In Reolink Playback, inspect the label on the same clip. Apple Home's classification can come from the home hub's own video analysis.

If the camera still starts and you want to restore the stock image, use the saved official package for your exact hardware and consult [Reolink's downgrade guide](https://support.reolink.com/articles/16309488405657-How-to-Downgrade-Firmware-for-Cameras-or-NVRs/). If the updater declines the stock package or the camera will not boot, contact Reolink support. Recovery from a failed flash was not tested.

### Enable Pet recordings and push alerts in the Reolink app

To get both pet-tagged clips and phone alerts, select **Pet** (sometimes labeled **Animal**) in **Detection Type** in both schedules. Open the camera's settings in the Reolink app.

| What you want | Where to enable Pet / Animal |
| --- | --- |
| Pet-tagged recordings in Reolink Playback | **Camera Recording → Motion Recording Schedule → Detection Type**. Turn on Camera Recording, select **Pet / Animal**, and save. |
| Reolink push alerts on your phone | **Push Notifications → Schedule → Detection Type**. Turn on Push Notifications, select **Pet / Animal**, and save. |

Check that both schedules cover the hours you want. If the recording schedule is set to **Any Motion** only, the camera can report a Pet event in Home Assistant while Reolink Playback labels the clip as general motion. Check the label on a new clip after saving the change.

[Reolink recording schedule guide](https://support.reolink.com/articles/360003592694-How-to-Set-up-Record-Schedule-for-Reolink-Cameras-via-Reolink-App/) · [Reolink push notification guide](https://support.reolink.com/articles/360004189214-How-to-Enable-Push-Notifications-on-iOS-and-Android-Phones/)

## Home Assistant screenshots

Home Assistant Activity shows separate **Pet** and **Motion** events. The Pet sensor changes to **Detected** and then **Clear**.

![Home Assistant Activity showing Pet and Motion detection and clear events](docs/images/ha-pet-activity.png)

The Reolink device page shows the tested hardware revision, the **Pet** sensor and the **AI pet sensitivity** control.

![Home Assistant device page showing the RLC-510A, its hardware revision, the Pet sensor, and pet sensitivity](docs/images/ha-pet-device.png)

## Reproduce the modification with AI

Download and extract the [exact stock PAK](#supported-firmware). Give an AI coding assistant local access to that file and this repository. If you prefer to avoid Python entirely, ask the assistant to reproduce the patch using local tools in another runtime. The Python source can serve as the reference for the binary layout, LZO blocks, and checksums. Use this prompt.

```text
Build the locally modified Reolink RLC-510A firmware for hardware IPC_523128M5MP.
Work on local files. Keep the original PAK intact and leave installation to me.
If Python is unavailable or I ask to avoid it, use another local runtime.
Read patch_firmware.py, ubifs_lzo.py, and lzo_encode.py as the reference implementation.

1. Open the official stock input:
   IPC_523128M5MP.951_24022167.RLC-510A.OV05A10.5MP.REOLINK.pak
   Require this input SHA-256:
   0f11d5cae82cde34819917ba5b99b978560409089b602652eb6176f09ed61d82

2. Locate /mnt/app/dvr.xml inside the PAK's UBIFS application filesystem.
   On the root XML element, change ai_type="7" to ai_type="23" (set bit 0x10).
   Remove the single redundant newline immediately before the final '/>'
   so the XML retains its exact original byte length.
   Compare the parsed XML before and after. The only changed value must be ai_type.

3. Rebuild the two LZO-compressed UBIFS data nodes at PAK offsets
   0x1EC10B7 and 0x1EC18A7. Preserve their original offsets and their exact
   uncompressed and compressed lengths. Recompute the two node CRC32
   checksums and the outer PAK CRC32 using the reference implementation.
   Preserve the embedded firmware version and every byte outside the two
   node payloads and the three checksum fields.

4. Decode the rebuilt nodes again and verify the XML, layout, and CRCs.
   Require this exact output SHA-256:
   9a91a9905bc664da3ab175a71d8d4ad1bf4ae633353188cbc367f2878a4dd749

5. Save the verified output under this exact filename:
   IPC_523128M5MP.952_24022167.RLC-510A.OV05A10.5MP.REOLINK.pak
   Change only the 951 token in the stock basename to 952. Keep every other
   part of the basename and the .pak extension. Save the PAK itself as a new
   file. Report its exact filename, SHA-256, and the checks that passed.

Stop and report any failed check or missing tool. Only save the final .pak
after all checks pass.
```

Before uploading, compare both the hash and the [exact output filename](#exact-output-filename) with the reference above.

## Report a result

If you test this, include the camera model, hardware version, input hash, and whether a real animal changed the Pet sensor state. Leave out serial numbers, MAC addresses, login details, and firmware files. Reolink firmware and bundled components are distributed by their respective rightsholders. This repository distributes the patcher source and documentation.
