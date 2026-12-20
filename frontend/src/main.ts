import { createApp } from "vue";

import App from "./App.vue";
import { VueQueryPlugin } from "@tanstack/vue-query";
import { queryClient } from "./app/query";
import { resetSessionNames } from "./app/sessionNames";
import { clearPageCache } from "./api/client";
import { authState } from "./app/auth";
import { startRouter } from "./app/router";
import { initEmbed } from "./app/embed";
import { initTheme } from "./app/theme";
import { forgetToken, resolveToken, setToken, setUnauthorizedHandler } from "./api/client";
import { t } from "./i18n";
import Icon from "./ui/Icon.vue";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/ep.css";
import "./styles/md.css";

const app = createApp(App);
app.use(VueQueryPlugin, { queryClient });
app.config.globalProperties.$t = t;
app.component("EpIcon", Icon);

setUnauthorizedHandler(() => {
  authState.loggedIn = false;
  forgetToken();
  queryClient.clear();
  clearPageCache();
  resetSessionNames();
});

initTheme();
initEmbed();
startRouter();
app.mount("#app");

void resolveToken()
  .then((token) => {
    if (token) {
      setToken(token);
      authState.loggedIn = true;
    }
  })
  .finally(() => {
    authState.checking = false;
  });
