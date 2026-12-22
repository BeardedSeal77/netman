# Feature: Wake-on-LAN

**Phase 0 (built)** · Business requirement BR-1 · Slice: `wol` (core only)

## Goal

Wake a sleeping or powered-off machine from the always-on TrueNAS host, then sign
in through Chrome Remote Desktop, whose host service is available at the Windows
sign-in screen.

## How it works

The core sends a magic packet (6 × `FF`, then the target MAC 16 times) as a UDP
broadcast on port 9 to the LAN broadcast address. No agent is involved: the target
is off.

- The packet is a layer-2 broadcast. It works only from a host on the same LAN
  segment, which is why the core runs with host networking on TrueNAS. It does
  not cross Tailscale.
- Each device has one or more WOL targets (MAC + broadcast address), configured
  in the deploy environment today and in the `device` table from Phase 1.
- From Phase 1, agents report their own MACs in inventory, so a device's WOL
  targets can be filled in automatically.

## Machine prerequisites

| Where | Setting |
|---|---|
| BIOS / UEFI | Wake on PCI-E device enabled; ErP / deep power saving disabled |
| NIC driver | Wake on Magic Packet enabled |
| Windows | Fast Startup off, if waking from a full shutdown must work |

## Portal

A Wake button per device. From Phase 1, the device card shows the agent coming
ONLINE after the wake, which confirms it worked.

## Acceptance criteria

- [ ] Waking a sleeping machine from the portal brings it online.
- [ ] Waking from shutdown works where Fast Startup is off.
- [ ] No MAC or IP address is stored in the repository.
- [ ] (Phase 1) The device shows ONLINE once its agent reconnects.
