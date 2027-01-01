// Shows which iai is installed and whether a newer one is out. Information
// only: nothing here, or in the bridge, can start an update.

const RELEASE = /^\d{1,4}(\.\d{1,4}){1,3}$/;

export function projectMemoryVersion(payload) {
  const release = (value) =>
    typeof value === "string" && RELEASE.test(value) ? value : null;
  const installed = release(payload?.installed);
  const available = installed ? release(payload?.available) : null;
  return {
    installed: installed ? `iai-pme ${installed}` : "not available",
    available: available !== null,
    title: available ? `iai ${available} is available` : "",
    detail: available
      ? `You have ${installed}. Version ${available} has not been checked with Orion yet, so please wait before updating. Orion depends on fixes made for the version you have.`
      : "",
  };
}

export function renderMemoryVersion(payload, root = document) {
  const view = projectMemoryVersion(payload);
  for (const node of root.querySelectorAll("[data-iai-version]")) {
    node.textContent = view.installed;
  }
  root.getElementById("memoryUpdateTitle").textContent = view.title;
  root.getElementById("memoryUpdateDetail").textContent = view.detail;
  root.getElementById("memoryUpdate").hidden = !view.available;

  const tab = root.getElementById("workspaceMemoryButton");
  tab.toggleAttribute("data-update-available", view.available);
  if (view.available) tab.setAttribute("aria-label", `MEMORY, ${view.title}`);
  else tab.removeAttribute("aria-label");
  return view;
}
