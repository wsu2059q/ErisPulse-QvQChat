import { reactive } from "vue";

export const authState = reactive({
  loggedIn: false,
  checking: true,
});
