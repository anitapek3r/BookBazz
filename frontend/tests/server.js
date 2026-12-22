import { AxiosError } from "axios";
import api from "../src/api/client";

/**
 * A pretend server. answers: { "POST /auth/login/": [status, data] }, or a function (request) => [status, data] that
 * may be async (a slow answer). [0] = no answer at all, like a server that is down. Everything else in the page is the real code,
 * including the API client. Returns the list of requests the page sent: [{ call, data }].
 */
export function fakeServer(answers) {
  const requests = [];
  api.defaults.adapter = async (config) => {
    const call = `${config.method.toUpperCase()} ${config.url}`;
    const data = typeof config.data === "string" ? JSON.parse(config.data) : config.data;
    requests.push({ call, data });
    if (!answers[call]) throw new Error(`The page asked for something the test didn't expect: ${call}`);
    const answer = answers[call];
    const [status, body] = typeof answer === "function" ? await answer(config) : answer;
    if (status === 0) throw new AxiosError("Network Error", "ERR_NETWORK", config);
    const response = { status, data: body, headers: {}, config };
    if (status >= 400) throw new AxiosError(`HTTP ${status}`, "ERR", config, null, response);
    return response;
  };
  return requests;
}

export const sent = (requests, call) => requests.filter((r) => r.call === call);
