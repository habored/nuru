const API_URL = "https://tabular-api.data.gouv.fr/api/resources/91fd139b-4c2a-4d36-b05b-8607b41f1202/data/";
const GEO_API_URL = "https://geo.api.gouv.fr";
const DEPARTMENTS_API_URL = `${GEO_API_URL}/departements?fields=code,nom&format=json`;
const PAGE_SIZE = 10;
const REQUEST_TIMEOUT_MS = 15000;
const NEED_WALDEC_CODES = Object.freeze({
  psychological: Object.freeze(["017000", "017015", "019000", "019040"]),
  social: Object.freeze(["018000", "018025", "019000", "019004", "019005", "019010", "019016", "020000", "020005", "020010"]),
  university: Object.freeze(["015000", "015025", "015030", "015065"]),
  discrimination: Object.freeze(["003000", "003035", "003040", "003050", "004000", "004025", "004035"]),
  isolation: Object.freeze(["009000", "009005", "014000", "014035", "014040", "015000", "015065", "019000", "019040"]),
  "student-life": Object.freeze(["009000", "009005", "014000", "014035", "014040", "015000", "015030", "015065", "015070"]),
  legal: Object.freeze(["004000", "004025", "004035"]),
  other: Object.freeze([]),
});
const COLUMNS = [
  "id",
  "titre",
  "objet",
  "objet_social1",
  "objet_social2",
  "adrs_codepostal",
  "adrs_libcommune",
  "siteweb",
  "maj_time",
  "date_disso",
];
const STATIC_ASSOS = Object.freeze([
  Object.freeze({
    searchName: "NIGHTLINE",
    label: "Nightline",
    description: "Écoute entre étudiant·es par téléphone et tchat, partout en France.",
    url: "https://www.nightline.fr/ma-nightline",
    actionText: "Accéder au service d'écoute",
  }),
  Object.freeze({
    searchName: "RESEAU LAHIKI",
    label: "Réseau Lahiki",
    description: "",
    url: "https://www.reseaulahiki.org",
    actionText: "Rechercher cette association sur Qwant",
  }),
]);
const MAIN_PUBLIC_RESOURCES = Object.freeze([
  Object.freeze({
    label: "Santé Psy Étudiant",
    description: "Service public pour trouver un psychologue et consulter gratuitement.",
    sourceLabel: "Dispositif public",
    url: "https://santepsy.etudiant.gouv.fr/",
    actionText: "Trouver un psychologue",
  }),
]);

const form = document.querySelector("#search-form");
const departmentSelect = document.querySelector("#department");
const communeSelect = document.querySelector("#commune");
const communeStatus = document.querySelector("#commune-status");
const needSelect = document.querySelector("#need");
const urgentHelp = document.querySelector("#urgent-help");
const submitButton = document.querySelector("#search-button");
const statusMessage = document.querySelector("#message");
const resultCount = document.querySelector("#result-count");
const resultsElement = document.querySelector("#results-list");
const pagination = document.querySelector("#pagination");
const previousButton = document.querySelector("#previous-page");
const nextButton = document.querySelector("#next-page");
const pageIndicator = document.querySelector("#page-indicator"); 

let activeSearch = null;
let requestController = null;
let requestVersion = 0;
let communeRequestController = null;
let communeRequestVersion = 0;
let availableDepartments = new Map();
let departmentTerritories = new Map();

const hasCompleteSearchUi = Boolean(
  form
  && departmentSelect
  && communeSelect
  && communeStatus
  && needSelect
  && urgentHelp
  && submitButton
  && statusMessage
  && resultsElement
  && resultCount
  && pagination
  && previousButton
  && nextButton
  && pageIndicator,
);

if (hasCompleteSearchUi) {
  loadDepartments();
  departmentSelect.addEventListener("change", handleDepartmentChange);
  communeSelect.addEventListener("change", handleCriteriaChange);
  needSelect.addEventListener("change", handleNeedChange);

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (needSelect.value === "urgent") {
      showUrgentHelp();
      return;
    }

    const departmentName = availableDepartments.get(departmentSelect.value);
    if (!departmentName) {
      setStatus("Choisis un département avant de lancer la recherche.", "error");
      return;
    }

    const needCodes = NEED_WALDEC_CODES[needSelect.value];
    if (!Array.isArray(needCodes)) {
      setStatus("Choisis un type de besoin dans la liste.", "error");
      return;
    }

    const selectedNeed = needSelect.options[needSelect.selectedIndex];
    activeSearch = {
      departmentCode: departmentSelect.value,
      departmentName,
      postalCodes: null,
      communeName: communeSelect.value,
      needCodes,
      needLabel: selectedNeed.textContent,
      page: 1,
      total: 0,
    };
    urgentHelp.hidden = true;
    loadResults();
  });

  previousButton.addEventListener("click", () => {
    if (activeSearch && activeSearch.page > 1) {
      activeSearch.page -= 1;
      loadResults();
    }
  });

  nextButton.addEventListener("click", () => {
    if (activeSearch && activeSearch.page < Math.ceil(activeSearch.total / PAGE_SIZE)) {
      activeSearch.page += 1;
      loadResults();
    }
  });
} else if (form) {
  console.error("Interface de recherche incomplète : le formulaire ne peut pas être initialisé.");
}


async function loadDepartments() {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  setStatus("Chargement de la liste des départements…");
  departmentSelect.disabled = true;
  updateSearchButton();

  try {
    const response = await fetch(DEPARTMENTS_API_URL, {
      method: "GET",
      mode: "cors",
      credentials: "omit",
      cache: "no-store",
      referrerPolicy: "no-referrer",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });

    if (!response.ok) {
      throw new Error(`L'API géographique a répondu avec le code HTTP ${response.status}.`);
    }

    const departments = await response.json();
    if (!Array.isArray(departments) || departments.length === 0
      || departments.some((department) => !isNonEmptyString(department.code)
        || !isNonEmptyString(department.nom))) {
      throw new Error("La liste des départements ne correspond pas au format attendu.");
    }

    availableDepartments = new Map(departments.map(({ code, nom }) => [code, nom]));
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = "Choisis un département";
    departmentSelect.replaceChildren(placeholder);

    for (const { code, nom } of departments) {
      const option = document.createElement("option");
      option.value = code;
      option.textContent = `${code} — ${nom}`;
      departmentSelect.append(option);
    }

    departmentSelect.disabled = false;
    setStatus("Choisis tes critères puis clique sur « Chercher ».");
    updateSearchButton();
  } catch (error) {
    const message = error.name === "AbortError"
      ? "Le chargement des départements a dépassé le délai prévu."
      : error.message;
    setStatus(`Impossible de charger les départements : ${message}`, "error");
  } finally {
    window.clearTimeout(timeoutId);
  }
}

function handleDepartmentChange() {
  invalidateCurrentSearch();
  const departmentCode = departmentSelect.value;
  const hasDepartment = Boolean(departmentCode);
  communeSelect.classList.toggle("visually-hidden", !hasDepartment);
  communeStatus.hidden = hasDepartment;
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = departmentCode ? "Chargement des villes…" : "Choisis d'abord un département";
  communeSelect.replaceChildren(placeholder);
  communeSelect.disabled = hasDepartment;
  updateSearchButton();

  if (communeRequestController) communeRequestController.abort();
  communeRequestController = null;
  const currentVersion = ++communeRequestVersion;

  if (!departmentCode) {
    setCommuneStatus("Choisis un département pour charger les villes.");
    if (needSelect.value === "urgent") {
      setCriteriaStatus();
    } else {
      setStatus("Choisis un département puis un besoin.");
    }
    return;
  }

  const cachedTerritory = departmentTerritories.get(departmentCode);
  if (cachedTerritory) {
    populateCommuneSelect(cachedTerritory);
    setCriteriaStatus();
    updateSearchButton();
    return;
  }

  const controller = new AbortController();
  communeRequestController = controller;
  const timeoutId = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  setStatus(`Chargement des villes du département ${departmentCode}…`);

  getDepartmentTerritory(departmentCode, controller.signal)
    .then((territory) => {
      if (currentVersion !== communeRequestVersion) return;
      departmentTerritories.set(departmentCode, territory);
      populateCommuneSelect(territory);
      setCriteriaStatus();
      updateSearchButton();
    })
    .catch((error) => {
      if (currentVersion !== communeRequestVersion) return;
      const message = error.name === "AbortError"
        ? "Le chargement des villes a dépassé le délai prévu."
        : error.message;
      const allCommunesOption = document.createElement("option");
      allCommunesOption.value = "";
      allCommunesOption.textContent = "Toutes les villes du département";
      communeSelect.replaceChildren(allCommunesOption);
      communeSelect.disabled = false;
      setStatus(`Impossible de charger la liste des villes : ${message}. La recherche par département reste possible.`, "error");
      updateSearchButton();
    })
    .finally(() => {
      window.clearTimeout(timeoutId);
      if (currentVersion === communeRequestVersion) communeRequestController = null;
    });
}

function populateCommuneSelect(territory) {
  const allCommunesOption = document.createElement("option");
  allCommunesOption.value = "";
  allCommunesOption.textContent = "Toutes les villes du département";
  communeSelect.replaceChildren(allCommunesOption);

  for (const communeName of territory.communes) {
    const option = document.createElement("option");
    option.value = communeName;
    option.textContent = communeName;
    communeSelect.append(option);
  }

  communeSelect.disabled = false;
}

async function getDepartmentTerritory(departmentCode, signal) {
  const url = `${GEO_API_URL}/departements/${encodeURIComponent(departmentCode)}/communes?fields=nom,codesPostaux&format=json`;
  const response = await fetch(url, {
    method: "GET",
    mode: "cors",
    credentials: "omit",
    cache: "no-store",
    referrerPolicy: "no-referrer",
    headers: { Accept: "application/json" },
    signal,
  });

  if (!response.ok) {
    throw new Error(`L'API géographique a répondu avec le code HTTP ${response.status}.`);
  }

  const records = await response.json();
  if (!Array.isArray(records) || records.length === 0
    || records.some((commune) => !commune || !isNonEmptyString(commune.nom)
      || (commune.codesPostaux !== undefined && !Array.isArray(commune.codesPostaux)))) {
    throw new Error("La liste des communes ne correspond pas au format attendu.");
  }

  const postalCodes = Array.from(new Set(records
    .flatMap((commune) => Array.isArray(commune.codesPostaux) ? commune.codesPostaux : [])
    .filter((code) => typeof code === "string" && /^\d{5}$/.test(code))));
  if (postalCodes.length === 0) {
    throw new Error("Aucun code postal n'a été fourni pour ce département.");
  }

  const communes = Array.from(new Set(records.map((commune) => commune.nom.trim())))
    .sort((left, right) => left.localeCompare(right, "fr"));

  return { postalCodes, communes };
}

function invalidateCurrentSearch() {
  if (requestController) requestController.abort();
  requestController = null;
  requestVersion += 1;
  activeSearch = null;
  communeSelect.removeAttribute("aria-invalid");
  clearResults();
  urgentHelp.hidden = needSelect.value !== "urgent";
  setLoading(false);
}

function handleNeedChange() {
  invalidateCurrentSearch();
  if (needSelect.value === "urgent") {
    showUrgentHelp();
    return;
  }

  updateSearchButton();
  setStatus(needSelect.value
    ? "Clique sur « Chercher » pour actualiser les résultats."
    : "Choisis un besoin puis clique sur « Chercher ».");
}

function showUrgentHelp() {
  clearResults();
  activeSearch = null;
  urgentHelp.hidden = false;
  urgentHelp.focus();
  setStatus("Une recherche dans le RNA ne convient pas pour une urgence. Les ressources d'aide directe sont affichées ici.");
  updateSearchButton();
}

function handleCriteriaChange() {
  invalidateCurrentSearch();
  updateSearchButton();
  setCriteriaStatus();
}

function setCriteriaStatus() {
  setStatus(needSelect.value === "urgent"
    ? "L'aide d'urgence reste affichée ; aucune recherche RNA ne sera lancée."
    : "Clique sur « Chercher » pour actualiser les résultats.");
}

function updateSearchButton(isLoading = false) {
  const isUrgent = needSelect.value === "urgent";
  submitButton.disabled = isLoading || !needSelect.value
    || (!isUrgent && (!departmentSelect.value || communeSelect.disabled));
}

function buildApiUrl(search) {
  const params = new URLSearchParams({
    date_disso__exact: "-infinity",
    page: String(search.page),
    page_size: String(PAGE_SIZE),
    columns: COLUMNS.join(","),
  });
  params.set("siteweb__sort", "asc");
  params.set("titre__sort", "asc");

  // Filtre obligatoire : département
  params.set("adrs_codepostal__in", search.postalCodes.join(","));

  const filterGroups = [];
  if (isNonEmptyString(search.communeName)) {
    const communeFilters = getCommuneNameVariants(search.communeName)
      .map((name) => `adrs_libcommune__exact.${name}`);
    filterGroups.push(communeFilters);
  }

  if (Array.isArray(search.needCodes) && search.needCodes.length > 0) {
    const needFilters = search.needCodes
      .filter((code) => /^\d{6}$/.test(code))
      .flatMap((code) => [
        `objet_social1__exact.${code}`,
        `objet_social2__exact.${code}`,
      ]);
    if (needFilters.length > 0) filterGroups.push(needFilters);
  }

  if (isNonEmptyString(search.keyword)) {
    const keyword = `"${search.keyword.trim().replace(/\\/g, "\\\\").replace(/"/g, '\\"')}"`;
    filterGroups.push([
      `titre__contains.${keyword}`,
      `objet__contains.${keyword}`,
    ]);
  }

  if (filterGroups.length > 0) {
    const filter = filterGroups.length === 1
      ? filterGroups[0].join(",")
      : `and(${filterGroups.map((group) => `or(${group.join(",")})`).join(",")})`;
    params.set("or", `(${filter})`);
  }

  // Uniquement les associations ayant un site web renseigné
  if (search.onlyWithWebsite) {
    params.set("siteweb__isnotnull", "");
  }

  return `${API_URL}?${params.toString()}`;
}

function getCommuneNameVariants(name) {
  const withoutAccents = name.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  return Array.from(new Set([
    name,
    name.toLocaleUpperCase("fr-FR"),
    name.toLocaleLowerCase("fr-FR"),
    withoutAccents,
    withoutAccents.toLocaleUpperCase("fr-FR"),
    withoutAccents.toLocaleLowerCase("fr-FR"),
  ]));
}

async function loadResults() {
  if (!activeSearch) return;

  if (requestController) requestController.abort();
  const controller = new AbortController();
  requestController = controller;
  const currentVersion = ++requestVersion;
  const search = activeSearch;
  const timeoutId = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  setLoading(true);
  setStatus(`Préparation du filtre pour ${getSearchAreaLabel(search)}…`);
  clearResults();

  try {
    if (!search.postalCodes) {
      const territory = departmentTerritories.get(search.departmentCode)
        || await getDepartmentTerritory(search.departmentCode, controller.signal);
      departmentTerritories.set(search.departmentCode, territory);
      search.postalCodes = territory.postalCodes;
      if (search.communeName && !territory.communes.includes(search.communeName)) {
        communeSelect.setAttribute("aria-invalid", "true");
        throw new Error("La ville choisie ne correspond pas au département sélectionné. Choisis une ville dans la liste du département.");
      }
    }

    if (currentVersion !== requestVersion) return;
    setStatus("Interrogation de l'API du Répertoire national des associations…");

    const response = await fetch(buildApiUrl(search), {
      method: "GET",
      mode: "cors",
      credentials: "omit",
      cache: "no-store",
      referrerPolicy: "no-referrer",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });

    if (!response.ok) {
      throw new Error(`L'API a répondu avec le code HTTP ${response.status}.`);
    }

    const payload = await response.json();
    if (!Array.isArray(payload.data)
      || payload.data.some((row) => !row || typeof row !== "object" || Array.isArray(row))
      || !payload.meta
      || !Number.isInteger(payload.meta.total)) {
      throw new Error("La réponse de l'API ne correspond pas au format attendu.");
    }

    if (currentVersion !== requestVersion) return;
    search.total = payload.meta.total;
    renderResults(payload.data);
    renderPagination();

    if (payload.data.length === 0) {
      setStatus(`Cherche avec moins de critères (ville ou besoin). Aucune association du trouvée ne signifie pas qu'aucune aide n'existe.`);
    } else {
      setStatus(`Résultats affichés. Les données affichées ne sont pas vérifiées manuellement. L'inscription au registre national ne garantit pas la qualité ni la disponibilité des url. Vérifie les informations auprès de chaque structure. La recherche ne trouve que les fiches du RNA avec un code postal renseigné.`);
    }
  } catch (error) {
    if (currentVersion !== requestVersion) return;

    if (error.name === "AbortError") {
      setStatus("La recherche a dépassé le délai prévu ou a été interrompue. Réessaie ; les ressources d'urgence restent disponibles ci-dessus.", "error");
    } else {
      setStatus(`La recherche est momentanément indisponible : ${error.message} Les ressources d'urgence restent disponibles ci-dessus.`, "error");
    }
    resultCount.textContent = "";
    pagination.hidden = true;
  } finally {
    window.clearTimeout(timeoutId);
    if (currentVersion === requestVersion) {
      requestController = null;
      setLoading(false);
    }
  }
}

function renderResults(rows) {
    const ICONIFY_API_URL = "https://api.iconify.design/";
    let iconLoadErrorShown = false;
    function createIconifyImage(iconName, className, color, size) {
      const [prefix, name] = iconName.split("/");
      if (!/^[a-z0-9-]+$/i.test(prefix || "") || !/^[a-z0-9-]+$/i.test(name || "")) {
        throw new Error(`Identifiant d'icône Iconify invalide : ${iconName}.`);
      }
      const url = new URL(`${prefix}/${name}.svg`, ICONIFY_API_URL);
      url.searchParams.set("width", String(size));
      url.searchParams.set("height", String(size));
      url.searchParams.set("color", color);
      const icon = document.createElement("img");
      icon.className = "iconify-icon" + (className?"":` ${className}`);
      icon.alt = "";
      icon.setAttribute("aria-hidden", "true");
      icon.referrerPolicy = "no-referrer";
      icon.decoding = "async";
      icon.addEventListener("error", () => {
        icon.remove();
        showIconLoadError();
      }, { once: true });
      icon.src = url.href;
      return icon;
    }

    function showIconLoadError() {
      if (iconLoadErrorShown) return;
      iconLoadErrorShown = true;
      showGlobalError("L'API Iconify n'a pas chargé une ou plusieurs icônes ; le site reste utilisable.");
    }

    function showGlobalError(message) {
      const error = document.createElement("p");
      error.className = "partial-error";
      error.setAttribute("role", "alert");
      error.textContent = message;
      document.body.prepend(error);
    }
  
  const fragment = document.createDocumentFragment();

  for (const row of rows) {
    const card = document.createElement("div");
    card.className = "button asso-card";

    const heading = document.createElement("h3");
    heading.textContent = typeof row.titre === "string" && row.titre.trim() ? row.titre : "Association sans nom";
    card.append(heading);

    const location = [row.adrs_libcommune, row.adrs_codepostal].filter(isNonEmptyString).join(" · ");
    const meta = document.createElement("div");
    meta.className = "asso-meta";
    meta.textContent = location || "Territoire non renseigné";
    if (isNonEmptyString(row.maj_time)) {
      meta.textContent += ` · Donnée mise à jour le ${formatDate(row.maj_time)}`;
    }
    card.append(meta);

    const website = safeHttpsUrl(row.siteweb);
    if (website) {
      const rnaLink = document.createElement("a");
      rnaLink.href = website;
      rnaLink.style.content = "";
      rnaLink.target = "_blank";
      rnaLink.rel = "noopener noreferrer";
      rnaLink.title = "Visiter le site de l'association (nouvel onglet)";
      rnaLink.setAttribute("aria-label", rnaLink.title);
      meta.append(rnaLink);
    }
    
    const searchLink = document.createElement("a");
    searchLink.className = "qwant";
    searchLink.href = buildQwantSearchUrl(row);
    searchLink.style.content = "";
    searchLink.target = "_blank";
    searchLink.rel = "noopener noreferrer";
    searchLink.title = website ? "Le site ne fonctionne pas ? Chercher sur Qwant" : "Rechercher cette association sur Qwant (nouvel onglet)";
    meta.append(searchLink);

    fragment.append(card);
    if (isNonEmptyString(row.objet)) {
      const description = document.createElement("div");
      description.textContent = row.objet;
      card.append(description);
    }

  }

  resultsElement.replaceChildren(fragment);
  const totalPages = Math.max(1, Math.ceil(activeSearch.total / PAGE_SIZE));
  resultCount.textContent = `${activeSearch.total.toLocaleString("fr-FR")} associations issus du RNA pour ${getSearchAreaLabel(activeSearch)}${getNeedDescription(activeSearch)} · page ${activeSearch.page} sur ${totalPages}`;
}

function renderPagination() {
  const totalPages = Math.ceil(activeSearch.total / PAGE_SIZE);
  pagination.hidden = totalPages <= 1;
  previousButton.disabled = activeSearch.page <= 1;
  nextButton.disabled = activeSearch.page >= totalPages;
  pageIndicator.textContent = `Page ${activeSearch.page} sur ${totalPages}`;
}

function getSearchAreaLabel(search) {
  return search.communeName
    ? `${search.communeName} (${search.departmentName})`
    : search.departmentName;
}

function getNeedDescription(search) {
  return search.needCodes.length > 0
    ? ` · besoin : « ${search.needLabel} »`
    : " · sans filtre WALDEC";
}

function setLoading(isLoading) {
  updateSearchButton(isLoading);
  previousButton.disabled = isLoading || !activeSearch || activeSearch.page <= 1;
  nextButton.disabled = isLoading || !activeSearch || activeSearch.page >= Math.ceil((activeSearch?.total || 0) / PAGE_SIZE);
 }

function setStatus(message, kind = "info") {
  statusMessage.textContent = message;
  statusMessage.dataset.kind = kind;
}

function setCommuneStatus(message, kind = "info") {
  communeStatus.textContent = message;
  communeStatus.dataset.kind = kind;
}

function clearResults() {
  resultsElement.replaceChildren();
  resultCount.textContent = "";
  pagination.hidden = true;
}

function isNonEmptyString(value) {
  return typeof value === "string" && value.trim().length > 0;
}

function safeHttpsUrl(value) {
  if (!isNonEmptyString(value)) return null;
  let candidate = value.trim().replace(/^https?:/i, "").replace(/^\/+/, "");
  candidate = candidate.replace(/^(www\.)?instagram\.com(?=[^/?#])/i, "$&/");
  try {
    const url = new URL(`https://${candidate}`);
    if (url.protocol !== "https:" || url.username || url.password) return null;
    if (url.port && url.port !== "443") return null;
    const labels = url.hostname.split(".");
    if (labels.length < 2
      || !/[a-z]/i.test(labels[labels.length - 1])
      || labels.some((label) => !/^[a-z\d](?:[a-z\d-]*[a-z\d])?$/i.test(label))) {
      return null;
    }
    return url.href;
  } catch {
    return null;
  }
}

function buildQwantSearchUrl(row) {
  const terms = ["Site officiel de l'association", `"${row.titre}"`,  row.adrs_libcommune]
    .filter(isNonEmptyString);
  const url = new URL("https://www.qwant.com/");
  url.searchParams.set("q", `${terms.join(" ")}`.trim());
  return url.href;
}

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium" }).format(date);
}
