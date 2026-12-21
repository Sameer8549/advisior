import { proxyToBackend, type PagesFunctionContext } from "../proxy";

export const onRequest = (context: PagesFunctionContext): Promise<Response> =>
  proxyToBackend(context);
