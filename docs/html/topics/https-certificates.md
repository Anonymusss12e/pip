(SSL Certificate Verification)=

# HTTPS Certificates

```{versionadded} 1.3

```

By default, pip will perform SSL certificate verification for network
connections it makes over HTTPS. These serve to prevent man-in-the-middle
attacks against package downloads.

## Using a specific certificate store

The `--cert` option (and the corresponding `PIP_CERT` environment variable)
allow users to specify a different certificate store/bundle for pip to use. It
is also possible to use `REQUESTS_CA_BUNDLE` or `CURL_CA_BUNDLE` environment
variables.

If you need a specific certificate bundle, you can download the
[Mozilla CA bundle provided by the curl project](https://curl.se/docs/caextract.html).

## Using system certificate stores

```{versionadded} 24.2

```

```{note}
Versions of pip prior to v24.2 did not use system certificates by default.
To use system certificates with pip v22.2 or later, you must opt-in using the `--use-feature=truststore` CLI flag.
```

By default
system certificates are used in addition to certifi to verify HTTPS connections.
This functionality is provided through the {pypi}`truststore` package.

If you encounter a TLS/SSL error when using the `truststore` feature you should
open an issue on the [truststore GitHub issue tracker] instead of pip's issue
tracker. The maintainers of truststore will help diagnose and fix the issue.

To opt-out of using system certificates you can pass the `--use-deprecated=legacy-certs`
flag to pip.

[truststore github issue tracker]:
  https://github.com/sethmlarson/truststore/issues


## Requiring TLS 1.3

The optional `--require-tls13` flag requires TLS 1.3 or newer for network
connections made by pip's HTTPS transport, including HTTPS proxies.
It does not disable certificate or hostname verification. HTTP package URLs
(including redirects to HTTP) and `--trusted-host` are incompatible with this
option. HTTP CONNECT proxies remain usable: TLS 1.3 is required for the
tunneled HTTPS connection, not the plaintext connection to the HTTP proxy.
Local files remain usable. The default TLS configuration is unchanged when
the option is absent. Cached downloads do not establish a new TLS connection;
this option does not attest the transport used to obtain earlier cache entries.
It is not a policy for external version-control clients or arbitrary build
backend code.
