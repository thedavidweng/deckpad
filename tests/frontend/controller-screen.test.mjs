import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { runInNewContext } from 'node:vm';
import test from 'node:test';

// Compile with the TypeScript compiler already used by the official Decky Rollup preset.
const ts = createRequire(import.meta.resolve('@decky/rollup'))('typescript');

// Transpile and evaluate the real extracted modules so tests exercise them rather than mocks.
function compileSource(path) {
  const source = readFileSync(new URL(`../../src/${path}`, import.meta.url), 'utf8');
  return ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, jsx: ts.JsxEmit.ReactJSX },
    fileName: path,
  }).outputText;
}

const REAL_MODULES = new Map([
  ['./status_copy', 'status_copy.ts'],
  ['./qam_sections', 'qam_sections.tsx'],
]);

function loadRealModule(name, require) {
  const exports = {};
  runInNewContext(compileSource(REAL_MODULES.get(name)), { console, exports, require });
  return exports;
}

function outlineModule(useGamepadPreview = () => null) {
  const jsx = (type, props) => ({ type, props });
  const sources = {
    'react/jsx-runtime': { jsx, jsxs: jsx },
    '@decky/ui': { IconsModule: { XboxOneControllerFrontOutline: () => null } },
    './backend': { useGamepadPreview },
  };
  const exports = {};
  const require = name => {
    assert.ok(Object.hasOwn(sources, name), `unexpected import: ${name}`);
    return sources[name];
  };
  runInNewContext(compileSource('gamepad_outline.tsx'), { console, exports, require });
  return exports;
}

function previewReport(buttons = []) {
  return {
    buttons,
    left_stick: [0.25, -0.5],
    right_stick: [-0.25, 0.5],
    left_trigger: 0.37,
    right_trigger: 0.73,
  };
}

function triggerFillStyle(tree, index) {
  const trigger = tree.props.children[1].props.children[index];
  const triggerTree = trigger.type(trigger.props);
  return triggerTree.props.children[1].props.children.props.style;
}

async function screen(store) {
  const effects = [], calls = [];
  const window = { SteamUIStore: store };
  const LiveGamepadOutline = () => null;
  const sources = {
    react: {
      useState: value => [value, () => {}],
      useRef: value => ({ current: value }),
      useEffect: effect => effects.push(effect),
    },
    'react/jsx-runtime': {
      jsx: (type, props) => ({ type, props }),
      jsxs: (type, props) => ({ type, props }),
    },
    '@decky/ui': {
      Focusable: 'Focusable',
      GamepadButton: { STEAM_GUIDE: 12, STEAM_QUICK_MENU: 13 },
      Navigation: { NavigateBack: () => calls.push('back'), CloseSideMenus: () => calls.push('close menus') },
    },
    './backend': {
      useControllerModeState: () => ({ status: 'on', quit_combo: true, connection: 'idle', hosts: [] }),
      useGamepadPreview: () => { throw new Error('preview must stay in the leaf outline'); },
      connectedHostName: () => undefined,
      hostNames: () => new Map(),
    },
    './gamepad_outline': { LiveGamepadOutline },
  };
  const realCache = {};
  const exports = {};
  const require = name => {
    if (REAL_MODULES.has(name)) {
      realCache[name] ??= loadRealModule(name, require);
      return realCache[name];
    }
    assert.ok(Object.hasOwn(sources, name), `unexpected import: ${name}`);
    return sources[name];
  };
  runInNewContext(compileSource('controller_screen.tsx'), { window, console, exports, require });
  const tree = exports.ControllerScreen();
  return { window, effects, calls, tree, exports, LiveGamepadOutline };
}

test('cleanup uses the switch that disabled menus even if SteamUIStore changes', async () => {
  const calls = [];
  const s = await screen({
    DisableHomeAndQuickAccessButtons: () => calls.push('disable'),
    EnableHomeAndQuickAccessButtons: () => calls.push('enable'),
  });
  const cleanup = s.effects[0]();
  s.window.SteamUIStore = undefined;
  cleanup();
  assert.deepEqual(calls, ['disable', 'enable']);
});

test('a partial disable failure restores menus before exposing the error', async () => {
  const calls = [];
  const s = await screen({
    DisableHomeAndQuickAccessButtons: () => { calls.push('disable'); throw new Error('disable failed'); },
    EnableHomeAndQuickAccessButtons: () => calls.push('enable'),
  });
  assert.throws(() => s.effects[0](), /disable failed/);
  assert.deepEqual(calls, ['disable', 'enable']);
});

test('touch Close restores menus synchronously before navigating', async () => {
  const calls = [];
  const s = await screen({
    DisableHomeAndQuickAccessButtons: () => calls.push('disable'),
    EnableHomeAndQuickAccessButtons: () => calls.push('enable'),
  });
  s.effects[0]();
  s.exports.closeControllerScreen();
  assert.deepEqual(calls, ['disable', 'enable']);
  assert.deepEqual(s.calls, ['back', 'close menus']);
});

test('a failed restore remains owned for another restore attempt', async () => {
  let attempts = 0;
  const s = await screen({
    DisableHomeAndQuickAccessButtons() {},
    EnableHomeAndQuickAccessButtons() { if (++attempts === 1) throw new Error('enable failed'); },
  });
  s.effects[0]();
  assert.throws(() => s.exports.restoreSteamMenus(), /enable failed/);
  s.exports.restoreSteamMenus();
  assert.equal(attempts, 2);
});

test('the live preview hook is isolated inside the leaf outline', async () => {
  const s = await screen(undefined);
  const preview = [s.tree.props.children].flat().find(node => node?.type === s.LiveGamepadOutline);
  assert.equal(preview?.props.active, true);
});

test('the leaf outline subscribes with active and passes the preview through', () => {
  const report = previewReport(['a']);
  const active = [];
  const outline = outlineModule(value => { active.push(value); return report; });
  const tree = outline.LiveGamepadOutline({ active: true });
  assert.deepEqual(active, [true]);
  assert.equal(tree.type, outline.GamepadOutline);
  assert.equal(tree.props.report, report);
});

test('the outline maps every held button to the same drawing highlight', () => {
  const cases = [
    ['a', 'highlightSouth'], ['b', 'highlightEast'], ['x', 'highlightWest'], ['y', 'highlightNorth'],
    ['lb', 'highlightLeftBumper'], ['rb', 'highlightRightBumper'], ['view', 'highlightSelect'],
    ['menu', 'highlightStart'], ['guide', 'highlightGuide'], ['share', 'highlightCapture'],
    ['l3', 'highlightLeftStick'], ['r3', 'highlightRightStick'], ['dpad_up', 'highlightDPadUp'],
    ['dpad_down', 'highlightDPadDown'], ['dpad_left', 'highlightDPadLeft'], ['dpad_right', 'highlightDPadRight'],
  ];
  const outline = outlineModule();
  const heldProps = outline.GamepadOutline({ report: previewReport(cases.map(([button]) => button)) }).props.children[0].props;
  const emptyProps = outline.GamepadOutline({ report: previewReport() }).props.children[0].props;
  for (const [, highlight] of cases) {
    assert.equal(heldProps[highlight], true, highlight);
    assert.equal(emptyProps[highlight], false, highlight);
  }
});

test('trigger fill styles are reused at the same percentage', () => {
  const outline = outlineModule();
  const report = previewReport();
  const first = triggerFillStyle(outline.GamepadOutline({ report }), 0);
  const second = triggerFillStyle(outline.GamepadOutline({ report }), 0);
  assert.equal(first, second);
  assert.equal(first.width, '37%');
  assert.equal(triggerFillStyle(outline.GamepadOutline({ report }), 1).width, '73%');
});

test('capturing consumes game controls and leaves Steam menu button events alone', async () => {
  const s = await screen(undefined);
  const cancelled = [];
  const event = button => ({
    detail: { button },
    preventDefault: () => cancelled.push('default'),
    stopPropagation: () => cancelled.push('propagation'),
  });
  s.tree.props.onButtonDown(event(1));
  assert.deepEqual(cancelled, ['default', 'propagation']);
  s.tree.props.onButtonDown(event(12));
  s.tree.props.onButtonDown(event(13));
  assert.equal(cancelled.length, 2);
});

async function plugin(overrides) {
  const bindings = {
    definePlugin: factory => factory,
    routerHook: { addRoute() {}, removeRoute() {} },
    CONTROLLER_SCREEN_ROUTE: '/deckpad/controller',
    restoreSteamMenus: () => { throw new Error('enable failed'); },
    jsx: () => null,
    jsxs: () => null,
    Fragment: 'Fragment',
    ...overrides,
  };
  const realCache = {};
  const mockCache = {};
  const require = name => {
    if (REAL_MODULES.has(name)) {
      realCache[name] ??= loadRealModule(name, require);
      return realCache[name];
    }
    // Every other import is a mock: any named binding resolves to the override or a noop.
    mockCache[name] ??= new Proxy({}, {
      get: (_, key) => {
        if (key === '__esModule') return true;
        if (typeof key !== 'string') return undefined;
        return bindings[key] ?? (() => null);
      },
    });
    return mockCache[name];
  };
  const exports = {};
  runInNewContext(compileSource('index.tsx'), { console, exports, require });
  return exports.default();
}

test('dismount removes the route even when Steam refuses restoration', async () => {
  const removed = [];
  const p = await plugin({
    routerHook: { addRoute() {}, removeRoute: route => removed.push(route) },
  });
  assert.throws(() => p.onDismount(), /enable failed/);
  assert.deepEqual(removed, ['/deckpad/controller']);
});


test('every QAM action clears an old request error before sending a new request', async () => {
  const values = [], calls = [];
  const state = {
    status: 'on', connection: 'paused', hosts: [], quit_combo: true,
    pairing: { status: 'closed', seconds_left: null },
  };
  const jsx = (type, props) => ({ type, props });
  const p = await plugin({
    jsx, jsxs: jsx,
    useControllerModeState: () => state,
    useControllerScreenOpen: () => false,
    useState: value => [value, next => values.push(next)],
    hostNames: () => new Map(),
    setControllerMode: async () => { throw new Error('offline'); },
    allowReconnect: async () => calls.push('reconnect'),
    setPairingMode: async () => calls.push('pair'),
    setQuitCombo: async () => calls.push('setting'),
  });
  const content = p.content.type();
  const nodes = [];
  function visit(node) {
    if (!node?.props) return;
    nodes.push(node);
    for (const child of [node.props.children].flat()) visit(child);
  }
  visit(content);
  const toggle = nodes.find(node => node.props.label === 'Controller Mode');
  await toggle.props.onChange(false);
  assert.equal(values.at(-1), "Reload DeckPad from Decky's settings, then try again.");
  const connection = nodes.find(node => node.props.state && node.props.screenOpen === false);
  const pairing = nodes.find(node => node.props.pairing);
  const quit = nodes.find(node => node.props.label === 'Quit Combo');
  for (const component of [connection, pairing]) {
    nodes.length = 0;
    visit(component.type(component.props));
    await nodes.find(node => node.props.onClick).props.onClick();
  }
  await quit.props.onChange(false);
  assert.deepEqual(calls, ['reconnect', 'pair', 'setting']);
  assert.deepEqual(values.slice(-3), [null, null, null]);
});
