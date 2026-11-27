import http from 'k6/http';
import { check } from 'k6';
import exec from 'k6/execution';

const scenario = __ENV.SCENARIO || 'steady';
const base = Number(__ENV.BASE_RPS || 5);
const peak = Number(__ENV.PEAK_RPS || 40);
if (!Number.isSafeInteger(base) || !Number.isSafeInteger(peak) || base < 1 || peak < base) {
  throw new Error('BASE_RPS và PEAK_RPS phải là số nguyên dương, PEAK_RPS ≥ BASE_RPS.');
}
const common = { timeUnit: '1s', preAllocatedVUs: 16, maxVUs: 64, gracefulStop: '10s' };
const profiles = {
  smoke: { executor: 'constant-arrival-rate', rate: 1, duration: '10s' },
  steady: { executor: 'constant-arrival-rate', rate: base, duration: '4m' },
  ramp: {
    executor: 'ramping-arrival-rate', startRate: base,
    stages: [
      { duration: '1m', target: base }, { duration: '2m', target: peak },
      { duration: '1m', target: peak },
    ],
  },
  spike: {
    executor: 'ramping-arrival-rate', startRate: base,
    stages: [
      { duration: '1m', target: base }, { duration: '5s', target: peak },
      { duration: '2m', target: peak }, { duration: '5s', target: base },
      { duration: '50s', target: base },
    ],
  },
};
if (!Object.prototype.hasOwnProperty.call(profiles, scenario)) throw new Error('SCENARIO không hợp lệ.');
export const options = {
  scenarios: { store: { ...common, ...profiles[scenario] } },
  summaryTrendStats: ['avg', 'med', 'p(95)', 'p(99)'],
  maxRedirects: 0,
};

// Mỗi lượt gửi đúng 1 yêu cầu. Lịch cố định giữ cùng tỷ lệ truy cập giữa các cấu hình.
export default function () {
  const slot = exec.scenario.iterationInTest % 10;
  let path = '/?q=laptop';
  let endpoint = 'search';
  if (slot >= 6 && slot < 9) {
    path = '/flash-sale';
    endpoint = 'sale';
  } else if (slot === 9) {
    path = '/products/n14';
    endpoint = 'detail';
  }
  const response = http.get('http://127.0.0.1:8080' + path, {
    tags: { name: endpoint }, timeout: '5s', responseType: 'none',
  });
  check(response, { 'HTTP 200': value => value.status === 200 });
}
