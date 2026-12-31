// Copyright (c) Microsoft Corporation. All rights reserved.
// Licensed under the MIT License.

import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { PYTHON_SDK_PACKAGES, resolvePythonSdkVersions, selectPythonSdkVersions } from '../../src/python-versions.js'
import { pythonPolicyRuntime } from '../../src/python-runtime.js'

const runtime = {
  repo: process.cwd(),
  interpreter: 'missing-trusted-python-interpreter',
  pythonVersion: '3.11.9',
}

describe('python-versions', () => {
  it('resolves supported SDK releases without exhausting requests on old and preview history', async () => {
    const calls: string[] = []
    const releases = Object.fromEntries([
      ...Array.from({ length: 300 }, (_, index) => [`1.0.${index}`, [{}]]),
      ['1.10.0rc1', [{}]],
      ['1.9.1.dev1', [{}]],
      ['1.9.0', [{}]],
    ])
    const request = (async (input: string | URL | Request) => {
      const url = String(input)
      calls.push(url)
      const match = /\/pypi\/([^/]+)(?:\/([^/]+))?\/json$/.exec(url)!

      return Response.json(match[2]
        ? {
            info: {
              name: match[1],
              version: match[2],
              requires_python: '>=3.11',
              requires_dist: [],
              yanked: false,
            },
          }
        : { releases })
    }) as typeof fetch
    const selection = await resolvePythonSdkVersions(pythonPolicyRuntime(), '1.9.0', request)
    assert.deepEqual(selection.packages, Object.fromEntries(
      PYTHON_SDK_PACKAGES.map((name) => [name, '1.9.0'])
    ))
    assert.equal(calls.length, 10)
  })

  it('Python SDK metadata transport rejects HTTP failure before invoking policy', async () => {
    const request = (async (url: string | URL | Request, options?: RequestInit) => {
      assert.equal(String(url), 'https://pypi.org/pypi/microsoft-agents-activity/json')
      assert.equal(options?.redirect, 'error')
      assert.ok(options?.signal)

      return new Response('unavailable', { status: 503 })
    }) as typeof fetch
    await assert.rejects(resolvePythonSdkVersions(runtime, '1.9.0', request), /HTTP 503/)
  })

  it('Python SDK metadata transport rejects oversized streamed responses', async () => {
    let cancelled = false
    const stream = new ReadableStream<Uint8Array>({
      start (controller) {
        controller.enqueue(new Uint8Array(8 * 1024 * 1024 + 1))
      },
      cancel () {
        cancelled = true
      },
    })
    const request = (async () => new Response(stream)) as typeof fetch
    await assert.rejects(resolvePythonSdkVersions(runtime, '1.9.0', request), /size limit/)
    assert.equal(cancelled, true)
  })

  it('Python SDK policy reports a missing trusted interpreter as infrastructure failure', () => {
    assert.throws(() => selectPythonSdkVersions(runtime, '1.9.0', {}), /Cannot execute trusted Python tool/)
  })
})
