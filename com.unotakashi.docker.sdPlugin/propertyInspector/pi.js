// Property inspector without dependencies, from the Stream Dock skill's template.
// - Every element with data-setting="name" (and optional data-default) is bound to that setting; a change saves the
//   whole settings object with setSettings.
// - A <select data-source="containers"> is filled by the plugin: sendToPlugin {"request": "listContainers"} is answered
//   with sendToPropertyInspector {"containers": [{"id", "name"}]} or {"error": "..."}. Its first option stays.
// - After a turn of the knob the plugin sends {"settings": {...}}, so this page never saves the old choice again.
// - Elements with data-controller="Keypad" / "Knob" show only for that placement, elements with data-actions only for
//   those actions.
"use strict";

let socket = null;
let inspectorUUID = null;
let actionUUID = null;
let controller = null;
let controlContext = null; // the key or knob this page belongs to
let settings = {};
let containers = null; // null until the plugin answered
let retry = null; // the timer that asks again

function send(message) {
  if (socket && socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
}

function listContainers() {
  clearTimeout(retry);
  send({ event: "sendToPlugin", action: actionUUID, context: inspectorUUID, payload: { request: "listContainers" } });
}

function addOption(select, value, text) {
  const option = document.createElement("option");
  option.value = value;
  option.textContent = text;
  select.appendChild(option);
}

function fillContainers() {
  const select = document.querySelector("select[data-source='containers']");
  const saved = settings[select.dataset.setting] || select.dataset.default;
  while (select.options.length > 1) select.remove(1);
  (containers || []).forEach((container) => addOption(select, container.id, container.name));
  // Keep a saved container that is not listed, so opening the panel never changes the setting.
  if (saved !== select.dataset.default && !(containers || []).some((container) => container.id === saved)) {
    addOption(select, saved, containers === null ? saved : saved + " (not found)");
  }
}

function fill() {
  fillContainers();
  document.querySelectorAll("[data-setting]").forEach((element) => {
    const value = settings[element.dataset.setting];
    element.value = value === undefined || value === "" ? element.dataset.default : String(value);
    if (element.value === "") element.value = element.dataset.default; // a value the select does not offer
  });
  const action = (actionUUID || "").split(".").pop();
  document.querySelectorAll("[data-controller], [data-actions]").forEach((element) => {
    const { controller: placement, actions } = element.dataset;
    const elsewhere = placement !== undefined && controller !== null && placement !== controller;
    element.hidden = elsewhere || (actions !== undefined && !actions.split(" ").includes(action));
  });
  if (action === "control") document.getElementById("container").options[0].textContent = "Choose a container";
}

function save(element) {
  settings = { ...settings, [element.dataset.setting]: element.value };
  send({ event: "setSettings", context: inspectorUUID, payload: settings });
}

// Stream Dock calls this when the property inspector opens (the name is kept for Elgato compatibility).
// eslint-disable-next-line no-unused-vars
function connectElgatoStreamDeckSocket(port, uuid, registerEvent, appInfo, actionInfo) {
  inspectorUUID = uuid;
  try {
    const info = JSON.parse(actionInfo);
    actionUUID = info.action;
    controlContext = info.context || null;
    settings = (info.payload && info.payload.settings) || {};
    controller = (info.payload && info.payload.controller) || null;
  } catch (e) {
    settings = {};
  }
  fill();
  socket = new WebSocket("ws://127.0.0.1:" + port);
  socket.onopen = () => {
    send({ event: registerEvent, uuid: uuid });
    send({ event: "getSettings", context: uuid });
    listContainers();
  };
  socket.onmessage = (message) => {
    const data = JSON.parse(message.data);
    const payload = data.payload || {};
    if (data.event === "didReceiveSettings") {
      settings = payload.settings || {};
      fill();
    } else if (data.event === "sendToPropertyInspector") {
      const status = document.getElementById("message");
      if (payload.settings) {
        if (controlContext && data.context && ![controlContext, inspectorUUID].includes(data.context)) return; // another control's
        settings = payload.settings; // the knob was turned while this page is open
        fill();
      } else if (Array.isArray(payload.containers)) {
        clearTimeout(retry);
        containers = payload.containers;
        status.textContent = containers.length ? "" : "There are no containers.";
        fill();
      } else if (payload.error) {
        status.textContent = "Cannot list the containers: " + payload.error;
        clearTimeout(retry);
        retry = setTimeout(listContainers, 5000); // Docker may be starting
      }
    }
  };
}

document.addEventListener("change", (event) => {
  if (event.target.dataset && event.target.dataset.setting) save(event.target);
});
