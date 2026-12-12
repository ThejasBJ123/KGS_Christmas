function getCookie(name) {
  const cookies = document.cookie ? document.cookie.split(";") : [];
  for (let i = 0; i < cookies.length; i++) {
    const part = cookies[i].trim();
    if (part.startsWith(name + "=")) {
      return decodeURIComponent(part.slice(name.length + 1));
    }
  }
  return "";
}

window.kgsGetCsrfToken = function () {
  const fromCookie = getCookie("csrftoken");
  if (fromCookie) return fromCookie;
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute("content") || "" : "";
};

window.kgsApiFetch = async function (url, options = {}) {
  const headers = Object.assign(
    { "Content-Type": "application/json" },
    options.headers || {}
  );
  const method = (options.method || "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD") {
    headers["X-CSRFToken"] = window.kgsGetCsrfToken();
  }
  return fetch(url, Object.assign({ credentials: "same-origin" }, options, { headers }));
};
