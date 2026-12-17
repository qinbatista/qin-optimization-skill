/* Use the same scene list for the named game and the standalone file browser. */
function createSceneToolbar() {
  const actions = document.querySelector(".summary-actions");
  const picker = category.parentElement;
  const scenes = node("select");
  const copy = node("button");
  let feedback;
  document.documentElement.dataset.workspaceAppearance = "dark";
  document.title = data.title + tr(" · Unity assets", " · Unity 素材");
  el("title").title = data.title;
  const sky = node("div", "aurora");
  sky.setAttribute("aria-hidden", "true");
  for (const tone of ["blue", "rose", "mint"]) sky.append(node("div", tone));
  document.body.prepend(sky);
  scenes.id = "asset-categories";
  scenes.setAttribute("aria-label", tr("Filter by scene", "按场景查看素材"));
  for (const [index, scene] of choices.entries()) {
    const option = new Option(scene.name + " · " + size(scene.bytes), index);
    if (scene.guid) option.dataset.sceneGuid = scene.guid;
    scenes.add(option);
  }
  scenes.onchange = () => showScene(scenes.selectedIndex);
  picker.replaceChildren(node("span", "scene-caption", tr("Scene", "场景")), scenes);
  picker.hidden = !choices.length;
  copy.id = "scene-id";
  copy.hidden = true;
  actions.append(copy);

  function select(index) {
    clearTimeout(feedback);
    scenes.selectedIndex = index;
    const {guid} = choices[index];
    copy.hidden = !guid;
    if (!guid) return;
    const identity = data.projectId ? data.projectId + ":" + guid : guid;
    copy.title = identity;
    copy.dataset.sceneId = identity;
    copy.setAttribute("aria-label", tr("Copy scene ID ", "复制场景 ID ") + identity);
    const label = node("span", "", "ID");
    copy.replaceChildren(label, node("span", "guid", guid.slice(0, 8)));
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(identity);
        label.textContent = "✓";
        clearTimeout(feedback);
        feedback = setTimeout(() => { label.textContent = "ID"; }, 1400);
      } catch {
        el("detail-name").textContent = tr("Scene ID", "场景 ID");
        el("detail-body").textContent = identity;
        details.showModal();
      }
    };
  }

  if (!data.sceneOnly) return createProjectBrowser({actions, picker, scenes, copy, select});
  document.body.classList.add("scene-only");
  el("package-info").remove();
  return {select, visible: scene => scene?.items ?? [], detail: showPreview};
}

function showPreview(asset, fields) {
  if (asset.preview) {
    const image = node("img", "detail-image");
    image.src = asset.preview;
    image.alt = fileName(asset);
    image.onerror = () => image.remove();
    fields.before(image);
  }
  if (asset.dimensions) addField(fields, tr("Source dimensions", "源图尺寸"), asset.dimensions.join(" × ") + " px");
}
