import {
  ButtonItem,
  PanelSection,
  PanelSectionRow,
  ToggleField,
  staticClasses,
} from "@decky/ui";
import { definePlugin, routerHook } from "@decky/api";
import { useState } from "react";
import { Troubleshooting } from "./troubleshooting";
import { GamepadIcon } from "./gamepad_outline";
import {
  hostNames,
  setControllerMode,
  setQuitCombo,
  useControllerModeState,
} from "./backend";
import {
  CONTROLLER_SCREEN_ROUTE,
  ControllerScreen,
  closeControllerScreen,
  restoreSteamMenus,
  useControllerScreenOpen,
} from "./controller_screen";
import { ConnectionRows, PairedHostRows, PairingRows, Request, StatusRow } from "./qam_sections";
import { BACKEND_CONNECTING, NOT_RESPONDING, STATUS_DESCRIPTIONS } from "./status_copy";

function Content() {
  const state = useControllerModeState();
  const screenOpen = useControllerScreenOpen();
  const [requestError, setRequestError] = useState<string | null>(null);

  if (!state) {
    return (
      <PanelSection>
        <StatusRow label="DeckPad" description={BACKEND_CONNECTING} />
      </PanelSection>
    );
  }

  const busy = state.status === "starting" || state.status === "stopping";
  const checked = state.status === "on" || state.status === "starting" || state.status === "recovering";

  const request: Request = async (operation) => {
    setRequestError(null);
    try {
      await operation();
    } catch {
      setRequestError(NOT_RESPONDING);
    }
  };
  const names = hostNames(state.hosts);

  return (
    <>
      <PanelSection>
        <PanelSectionRow>
          <ToggleField
            label="Controller Mode"
            description={STATUS_DESCRIPTIONS[state.status]}
            checked={checked}
            disabled={busy}
            onChange={(enabled) => request(() => setControllerMode(enabled))}
          />
        </PanelSectionRow>
        {screenOpen && (
          <PanelSectionRow>
            <ButtonItem layout="below" onClick={closeControllerScreen}>
              Close Controller Screen
            </ButtonItem>
          </PanelSectionRow>
        )}
        {state.status === "on" && (
          <ConnectionRows state={state} names={names} screenOpen={screenOpen} request={request} />
        )}
        {state.status === "on" && <PairingRows pairing={state.pairing} request={request} />}
        {state.status === "on" && state.controls && !state.controls.available && (
          <StatusRow label="No input from the Deck's controls" description={state.controls.message} />
        )}
        {state.error && <StatusRow label={state.error.title} description={state.error.message} />}
        {requestError && <StatusRow label="DeckPad is not responding" description={requestError} />}
      </PanelSection>
      {(state.status === "on" || state.status === "off") && (
        <PairedHostRows state={state} names={names} request={request} />
      )}
      <PanelSection title="Settings">
        <PanelSectionRow>
          <ToggleField
            label="Quit Combo"
            description="Hold Menu + View + L1 + R1 to turn off Controller Mode. Turn this off if a game on the other device needs that combination."
            checked={state.quit_combo}
            onChange={(enabled) => request(() => setQuitCombo(enabled))}
          />
        </PanelSectionRow>
      </PanelSection>
      <Troubleshooting />
    </>
  );
}

export default definePlugin(() => {
  routerHook.addRoute(CONTROLLER_SCREEN_ROUTE, ControllerScreen, { exact: true });
  return {
    name: "DeckPad",
    titleView: <div className={staticClasses.Title}>DeckPad</div>,
    content: <Content />,
    icon: <GamepadIcon />,
    onDismount() {
      try {
        restoreSteamMenus();
      } finally {
        routerHook.removeRoute(CONTROLLER_SCREEN_ROUTE);
      }
    },
  };
});
