import { Status } from "./backend";

// Single source of truth for connection/status copy shared by the QAM panel (index.tsx,
// qam_sections.tsx) and the controller screen (controller_screen.tsx).

export const NOT_RESPONDING = "Reload DeckPad from Decky's settings, then try again.";

export const BACKEND_CONNECTING = "Connecting to the DeckPad backend…";

export const RECOVERY_DETAIL = "Controller Mode resumes as soon as it is back.";

export const CONNECTED_DETAIL = "Your controls are going to this device.";

export const RECONNECT_HINT =
  "A paired device reconnects on its own, or connect to this Deck from its Bluetooth settings.";

export const DISCONNECTED_LABEL = "Disconnected";

export const RECONNECT_BLOCKED_DETAIL = "Paired devices will not reconnect until you allow it.";

export const STATUS_DESCRIPTIONS: Record<Status, string> = {
  off: "Turn on to use this Deck as a Bluetooth controller for another device.",
  starting: "Turning on…",
  on: "This Deck is acting as a Bluetooth controller. Turn off to return to normal.",
  stopping: "Turning off…",
  recovering: `Bluetooth stopped. ${RECOVERY_DETAIL}`,
};
