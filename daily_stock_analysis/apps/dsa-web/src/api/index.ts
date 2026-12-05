import axios from 'axios';
import camelcaseKeys from 'camelcase-keys';
import { API_BASE_URL } from '../utils/constants';
import { attachParsedApiError } from './error';

declare module 'axios' {
  export interface AxiosRequestConfig {
    skipCamelCase?: boolean;
  }
}

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 自动 snake_case → camelCase 转换（含动态标的代码/中文策略名键的接口可通过 skipCamelCase 跳过）
apiClient.interceptors.response.use(
  (response) => {
    if (response.data && typeof response.data === 'object' && !response.config?.skipCamelCase) {
      response.data = camelcaseKeys(response.data, { deep: true });
    }
    return response;
  },
  (error) => {
    if (error.response?.status === 401) {
      const path = window.location.pathname + window.location.search;
      if (!path.startsWith('/login')) {
        const redirect = encodeURIComponent(path);
        window.location.assign(`/login?redirect=${redirect}`);
      }
    }
    attachParsedApiError(error);
    return Promise.reject(error);
  }
);

export default apiClient;
