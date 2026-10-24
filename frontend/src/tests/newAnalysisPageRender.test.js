import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import esbuild from 'esbuild';
import React from 'react';
import ReactDOMServer from 'react-dom/server';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

test('NewAnalysisPage renders Screen 2 (Upload & Lookup) without throwing exceptions', async () => {
  const result = await esbuild.build({
    entryPoints: [path.resolve(__dirname, '../pages/NewAnalysisPage.jsx')],
    bundle: true,
    write: false,
    format: 'cjs',
    platform: 'node',
    jsx: 'automatic',
    define: { 'import.meta.env': '{}' },
    external: [
      'react',
      'react-dom',
      'react-dom/server',
      'react-router-dom',
      'lucide-react',
      'axios',
      '../api/client',
      '../layouts/AppLayout',
      '../context/ToastContext',
    ],
  });

  const bundledCode = result.outputFiles[0].text;

  const m = { exports: {} };
  const mockRequire = (mod) => {
    if (mod === 'react') return React;
    if (mod === 'react/jsx-runtime') {
      return {
        jsx: (type, props, key) => React.createElement(type, { ...props, key }),
        jsxs: (type, props, key) => React.createElement(type, { ...props, key }),
        Fragment: React.Fragment,
      };
    }
    if (mod === 'react-router-dom') {
      return {
        useNavigate: () => () => {},
        useSearchParams: () => [new URLSearchParams(), () => {}],
        Link: ({ children }) => children,
      };
    }
    if (mod.includes('ToastContext')) {
      return { useToast: () => ({ showSuccess: () => {}, showError: () => {} }) };
    }
    if (mod.includes('AppLayout')) {
      return ({ children }) => React.createElement('div', { id: 'app-layout' }, children);
    }
    if (mod === 'lucide-react') {
      return new Proxy({}, { get: (t, p) => () => React.createElement('span', { 'data-icon': p }) });
    }
    if (mod.includes('client')) {
      return {
        fetchPatientById: async () => ({}),
        uploadAndValidateVcf: async () => ({}),
        fetchDemoVcf: async () => ({}),
        saveVcfCase: async () => ({}),
      };
    }
    return {};
  };

  const fn = new Function('module', 'exports', 'require', '__dirname', '__filename', bundledCode);
  fn(m, m.exports, mockRequire, __dirname, path.resolve(__dirname, '../pages/NewAnalysisPage.jsx'));

  const NewAnalysisPage = m.exports.default;
  const element = React.createElement(NewAnalysisPage);
  const html = ReactDOMServer.renderToString(element);

  assert.ok(html.length > 1000);
  assert.ok(html.includes('Patient Details'), 'Should render Patient Details');
  assert.ok(html.includes('Upload VCF File'), 'Should render Upload VCF File');
  assert.ok(html.includes('No Patient Verified'), 'Should render unverified initial state');
  assert.ok(html.includes('Next: Analyze'), 'Should render Next: Analyze button');
});

test('NewAnalysisPage renders Screen 3 (Progress & Results) without throwing exceptions', async () => {
  const result = await esbuild.build({
    entryPoints: [path.resolve(__dirname, '../pages/NewAnalysisPage.jsx')],
    bundle: true,
    write: false,
    format: 'cjs',
    platform: 'node',
    jsx: 'automatic',
    define: { 'import.meta.env': '{}' },
    external: [
      'react',
      'react-dom',
      'react-dom/server',
      'react-router-dom',
      'lucide-react',
      'axios',
      '../api/client',
      '../layouts/AppLayout',
      '../context/ToastContext',
    ],
  });

  let bundledCode = result.outputFiles[0].text;
  bundledCode = bundledCode.replace(/useState\)\(1\)/, 'useState)(2)');

  const m = { exports: {} };
  const mockRequire = (mod) => {
    if (mod === 'react') return React;
    if (mod === 'react/jsx-runtime') {
      return {
        jsx: (type, props, key) => React.createElement(type, { ...props, key }),
        jsxs: (type, props, key) => React.createElement(type, { ...props, key }),
        Fragment: React.Fragment,
      };
    }
    if (mod === 'react-router-dom') {
      return {
        useNavigate: () => () => {},
        useSearchParams: () => [new URLSearchParams(), () => {}],
        Link: ({ children }) => children,
      };
    }
    if (mod.includes('ToastContext')) {
      return { useToast: () => ({ showSuccess: () => {}, showError: () => {} }) };
    }
    if (mod.includes('AppLayout')) {
      return ({ children }) => React.createElement('div', { id: 'app-layout' }, children);
    }
    if (mod === 'lucide-react') {
      return new Proxy({}, { get: (t, p) => () => React.createElement('span', { 'data-icon': p }) });
    }
    if (mod.includes('client')) {
      return {
        fetchPatientById: async () => ({}),
        uploadAndValidateVcf: async () => ({}),
        fetchDemoVcf: async () => ({}),
        saveVcfCase: async () => ({}),
      };
    }
    return {};
  };

  const fn = new Function('module', 'exports', 'require', '__dirname', '__filename', bundledCode);
  fn(m, m.exports, mockRequire, __dirname, path.resolve(__dirname, '../pages/NewAnalysisPage.jsx'));

  const NewAnalysisPage = m.exports.default;
  const element = React.createElement(NewAnalysisPage);
  const html = ReactDOMServer.renderToString(element);

  assert.ok(html.length > 1000);
  assert.ok(html.includes('Analyzing:'), 'Should render Analyzing header');
  assert.ok(html.includes('Validating VCF file'), 'Should render timeline steps');
  assert.ok(html.includes('Analysis Details'), 'Should render Analysis Details');
  assert.ok(html.includes('Total variants'), 'Should render variant counts');
});
