# Changelog

## [2.0.2](https://github.com/kiongahq/docs/compare/v2.0.1...v2.0.2) (2026-12-18)


### Fixes

* **ci:** lock the diagram check's packages and update mermaid ([#87](https://github.com/kiongahq/docs/issues/87)) ([9d6bba9](https://github.com/kiongahq/docs/commit/9d6bba908849650ff09be462c56b0fa812b5b4d7))


### Documentation

* **access-control:** correct upgrade check source and taken-name advice ([e8261f3](https://github.com/kiongahq/docs/commit/e8261f36fbd9ade820bb11deadf8841414c35d7c))
* **access-control:** describe the upgrade check source and legacy bucket names exactly ([da3b646](https://github.com/kiongahq/docs/commit/da3b6462c938e4ceffcbd04df1bac461c24c07aa))
* **access-control:** say where the upgrade check comes from and how to fix a taken name ([b18b005](https://github.com/kiongahq/docs/commit/b18b005ed4c8c4cb6121ac140b6f4f28a4d2e6ad))
* **access:** add the policy upgrade check and pipeline ownership notes ([111bc8e](https://github.com/kiongahq/docs/commit/111bc8ee89e90cd6538431f58dc991d8760c386e))
* **access:** avoid an unknown word in the pipeline ownership note ([692543c](https://github.com/kiongahq/docs/commit/692543ce42072bb1950194381f363f7bf28eb6cf))
* distinguish released workflows from development previews ([1572889](https://github.com/kiongahq/docs/commit/15728894fd9f6d1fe7598454cc6043a02a6d238d))
* document run owners, sso functions, function schedules and shared sign-in limits ([#91](https://github.com/kiongahq/docs/issues/91)) ([44cdb0b](https://github.com/kiongahq/docs/commit/44cdb0b95ae0dc554badc06278adfe74ee2539dc))
* **installation:** distinguish current probes from versioned deployment checks ([dc398e4](https://github.com/kiongahq/docs/commit/dc398e4dba92573259f19064668e4551f0c23f11))
* **models:** align training, notebook and serving examples on MLflow 3.18.0 ([24af589](https://github.com/kiongahq/docs/commit/24af589f1ef40074c4cf5c4db21b3e145179d6b0))
* name the release that ships each feature ([#89](https://github.com/kiongahq/docs/issues/89)) ([35a5fc0](https://github.com/kiongahq/docs/commit/35a5fc0cba09670f078f2945bff776cde6fd332f))
* **onboarding:** verify predictions and explain workload boundaries ([6bbf304](https://github.com/kiongahq/docs/commit/6bbf304a501ab5c5fb29dd901fdac9a6ee32ea40))
* **onboarding:** verify the first prediction and detail access and recovery boundaries ([fbadd98](https://github.com/kiongahq/docs/commit/fbadd985180beab50cbc8ca7f0f3800a1bc2bf55))
* OpenBao secrets management ([#85](https://github.com/kiongahq/docs/issues/85)) ([6d929ef](https://github.com/kiongahq/docs/commit/6d929ef0ade4ddbd43957662ef8ef79bebc37390))
* **secrets:** rewrap as a chart Job and OpenBao snapshots with the bootstrap script ([#86](https://github.com/kiongahq/docs/issues/86)) ([204beb3](https://github.com/kiongahq/docs/commit/204beb31f526a56f7f55d5e9a720a6520a21c751))


### Automation

* **pages:** deploy releases from main, never from the tag ([3d372b9](https://github.com/kiongahq/docs/commit/3d372b9fa748dd0c056abd14d38b4ce08476d81f))


### Maintenance

* **deps:** move the site and the diagram check to mermaid 12.4.0 ([#90](https://github.com/kiongahq/docs/issues/90)) ([6da4f60](https://github.com/kiongahq/docs/commit/6da4f60bfebae599db1ade71130ab768bf26dfe8))

## [2.0.1](https://github.com/kiongahq/docs/compare/v2.0.0...v2.0.1) (2026-11-25)


### Documentation

* applications, functions, model canary, prerequisites and managed operations on Kubernetes ([#69](https://github.com/kiongahq/docs/issues/69)) ([3611b2e](https://github.com/kiongahq/docs/commit/3611b2e16fe64d05d0517e13d141666de8ec6952))
* container user, rebuild status, sign-in, model input example and SDK updates ([a7a4207](https://github.com/kiongahq/docs/commit/a7a4207a23636401df2c5359883fffa42c037c35))
* correct two notes about platform v0.2.1 behaviour ([309eaed](https://github.com/kiongahq/docs/commit/309eaed78123ab66325388170d02a0e0beb9f286))
* describe the console changes for roles, storage, workspaces, runs and agents ([661fccb](https://github.com/kiongahq/docs/commit/661fccbfb1ae385e275c1e89b5999ca447d4c953))
* **guides:** add verify, troubleshooting and related pages to the agent and platform guides ([2fe197e](https://github.com/kiongahq/docs/commit/2fe197edd2d5e88554600c06e6acdeac87003521))
* **guides:** add verify, troubleshooting and related pages to the model, pipeline and workspace guides ([74d8815](https://github.com/kiongahq/docs/commit/74d881591b50fbe3170589e0e81284efeff5bfc9))
* match console labels in the remaining guides, getting started and concepts ([7671865](https://github.com/kiongahq/docs/commit/7671865e9a6ea46993795da4d55388a19ba17117))
* **operations:** add verify, troubleshooting and related pages to the operations guides, quickstart steps and how-it-works ([dbf9547](https://github.com/kiongahq/docs/commit/dbf954774e63790248dfa259f6b440c4e68be595))
* **operations:** match console labels in operations and reference pages ([00fd0dd](https://github.com/kiongahq/docs/commit/00fd0dd257fddcaa60ee26055380649de85d216f))
* **structure:** check every page against the shape of its type ([#71](https://github.com/kiongahq/docs/issues/71)) ([f337802](https://github.com/kiongahq/docs/commit/f3378029bacce007e34b6af7258b8f97d443e8b8))
* **structure:** close the bypasses a review found in the structure check ([f78b456](https://github.com/kiongahq/docs/commit/f78b4565a1e4c04d8f369fa32db2abd0a547c292))

## [2.0.0](https://github.com/kiongahq/docs/compare/v1.1.0...v2.0.0) (2026-11-23)


### ⚠ BREAKING CHANGES

* documented names, variables and commands are renamed.

### Features

* a formatted, hourly changelog of every component's releases ([#60](https://github.com/kiongahq/docs/issues/60)) ([6bf8ffb](https://github.com/kiongahq/docs/commit/6bf8ffba7deb37698e64cc838fe13fd77fb31a6c))
* **brand:** the mountain mark on both documentation sites ([#61](https://github.com/kiongahq/docs/issues/61)) ([39a72fb](https://github.com/kiongahq/docs/commit/39a72fb5c1bc48e76339b4b77f9cafa6bbad5592))
* **design:** self-host licensed documentation typefaces ([90c0f10](https://github.com/kiongahq/docs/commit/90c0f1067ec4ca3daf708e419f8f2e21b3a0f2d1))
* **docs:** aggregate component releases and document updates ([e3371e1](https://github.com/kiongahq/docs/commit/e3371e147ad83cae74d05e1fec7dfd678f51cf83))
* **docs:** export non-secret interface configuration at build time ([23c1b76](https://github.com/kiongahq/docs/commit/23c1b76b81657ea57013718309c0c781bf749cff))
* **docs:** implement the React search and assistant interface ([6804ff8](https://github.com/kiongahq/docs/commit/6804ff8835464d8dc094f1dbfe5900b75d9b7372))
* **docs:** separate private engineering handbook and consolidate release navigation ([#62](https://github.com/kiongahq/docs/issues/62)) ([eca6ded](https://github.com/kiongahq/docs/commit/eca6dede256be6d06e1fedf8dcfb0db7add96200))
* **release:** publish a component changelog and release handbook ([47dcf88](https://github.com/kiongahq/docs/commit/47dcf882c350bce632e11ae293469c07110343d0))
* rename mlaiops to kionga ([#55](https://github.com/kiongahq/docs/issues/55)) ([fecfb32](https://github.com/kiongahq/docs/commit/fecfb32f9c5035b6b86bd5d12a33c414b9a337c3))
* **search:** rank documentation references for assistant responses ([07d6f45](https://github.com/kiongahq/docs/commit/07d6f45fed38db95c04e852844054b88087b492f))


### Fixes

* **references:** follow SDK subpackages and mixin classes ([#58](https://github.com/kiongahq/docs/issues/58)) ([c1c6a22](https://github.com/kiongahq/docs/commit/c1c6a220c0dfdfa8fc86f0c98b5f77c1e1aa047c))


### Documentation

* add agent teams guide, reference, operations and handbook pages ([#52](https://github.com/kiongahq/docs/issues/52)) ([1b09881](https://github.com/kiongahq/docs/commit/1b09881416447848878aa628f26badeaff8c6e07))
* Agent Designer fallbacks, extract and canvas editing ([e1e5b99](https://github.com/kiongahq/docs/commit/e1e5b9938dab904abe2c5cc3a2101a873164d84c))
* Agent Designer guide and agent graph reference ([2f9f940](https://github.com/kiongahq/docs/commit/2f9f940fbf8f39e6d1134bbe356156a1e7d87d56))
* **api:** update API reference and service endpoint routes ([9f92cef](https://github.com/kiongahq/docs/commit/9f92cefb2e5e555637440ea5ae35773441477258))
* **auth:** align SSO documentation with clean login routes ([33dd17f](https://github.com/kiongahq/docs/commit/33dd17f17a822a708854455e41a79b774ff3c697))
* avoid words outside the CI prose dictionary ([1d93838](https://github.com/kiongahq/docs/commit/1d9383870ed007b86141f95b1d799345dc8d54f1))
* clarify gateway routing and editorial content filtering ([cff6148](https://github.com/kiongahq/docs/commit/cff61486524b75a134cd9a81cf9ce4af2ba08798))
* **configuration:** drop the Kubeflow Pipelines variables ([#68](https://github.com/kiongahq/docs/issues/68)) ([d5fabe5](https://github.com/kiongahq/docs/commit/d5fabe54a17ac1af0b2da89f8ed2d2dcce597c36))
* **console:** document React navigation and publication workflows ([dd5d7b2](https://github.com/kiongahq/docs/commit/dd5d7b24337d78b07a7c9e067f9c278096bcd724))
* cover Docker and Podman on supported host systems ([cb85f34](https://github.com/kiongahq/docs/commit/cb85f3408c1e1dbb37ddd81dd891e8a387fd6793))
* describe versioned Langflow flow capture ([83fd56d](https://github.com/kiongahq/docs/commit/83fd56d0c5edccb8828909b1e850a5033cfd5a16))
* enable the Agent Designer runner on Kubernetes ([0911079](https://github.com/kiongahq/docs/commit/09110794a5184ad9a252b5ce5dcf15a821199dd0))
* explain managed Langflow publishing and remaining integrations ([24d34c7](https://github.com/kiongahq/docs/commit/24d34c7b59296d9b4c2bd220d8f1e91689b17a1b))
* guide Langflow workspace setup and current capabilities ([b6eeb10](https://github.com/kiongahq/docs/commit/b6eeb10ae84db31ec2ef417e47d0f1a5245663be))
* list managed Langflow runtime provider extensions ([84d5e55](https://github.com/kiongahq/docs/commit/84d5e559caf860b3f9d78efb6e6eb9b9dc912723))
* make local-up heals the engine, moves busy ports and builds what is missing ([d7b60b8](https://github.com/kiongahq/docs/commit/d7b60b8404925728c559351ecd9fc3015411dfd6))
* **operations:** local credential warning, consistent backups, guarded resets ([#51](https://github.com/kiongahq/docs/issues/51)) ([a86fb3b](https://github.com/kiongahq/docs/commit/a86fb3b2227b5b9f0fa9f39df865e89f5932f8c3))
* **readme:** describe documentation interface build requirements ([222a33c](https://github.com/kiongahq/docs/commit/222a33c6cbd7b898ded3d043ab0819d3090e5381))
* real screenshots in the Agent Designer guide ([ec5ff0e](https://github.com/kiongahq/docs/commit/ec5ff0e5fa0191ddb26583133cf06e13312e5578))
* reconcile frontend references with the compiled React console ([446aa64](https://github.com/kiongahq/docs/commit/446aa64ee289dd488d40605c1e359606c581e6f6))
* **references:** remove the temporary allowlist for merged settings ([#53](https://github.com/kiongahq/docs/issues/53)) ([08fd840](https://github.com/kiongahq/docs/commit/08fd840dec4a820c4acae383aa0ad6e2d3f491e4))
* **release:** align package installation and image references ([8c1115d](https://github.com/kiongahq/docs/commit/8c1115d591956c0df5eda3b353e60acd586c44ad))
* **release:** clarify maintainer review requirement ([f78dc3f](https://github.com/kiongahq/docs/commit/f78dc3f7d2d4c472adefdf888ffea1324dddb979))
* **release:** record PyPI hold and GitHub-only publication ([5bdd944](https://github.com/kiongahq/docs/commit/5bdd9441aaa64b197c71f46d78c6838096f47cca))
* **release:** record the PyPI hold and resume requirements ([b911571](https://github.com/kiongahq/docs/commit/b911571519cea95510d557921393327988504aa9))
* **release:** use explicit pull request terminology ([ee08e61](https://github.com/kiongahq/docs/commit/ee08e61ab81dcfb02105960d7ae998ea140e937a))
* router, join, flows, approvals, streaming, judged evaluations and operations ([3656089](https://github.com/kiongahq/docs/commit/36560895427569b3050aaba68fbde01af14d13a8))
* satisfy prose and style checks in Agent Designer pages ([a064f71](https://github.com/kiongahq/docs/commit/a064f71d649b0459c75d0995078bcee949972563))
* SDK errors, retries and agent teams ([#56](https://github.com/kiongahq/docs/issues/56)) ([170ab07](https://github.com/kiongahq/docs/commit/170ab075ea6b3c3ce0c0cf25fa98673cf93be2c5))
* **sdk:** explain PyPI installation availability ([0097859](https://github.com/kiongahq/docs/commit/009785959b7bc848e3841cdee91aec45a32bfade))
* **security:** clarify sole-maintainer release review ([1fad072](https://github.com/kiongahq/docs/commit/1fad07286e173d132c3d23076ba4592651238dd2))
* **setup:** update installation and quickstart application links ([deaa30b](https://github.com/kiongahq/docs/commit/deaa30b549339fce94804b2db62e4a9731e3fb92))
* state Langflow API network boundary ([04d7682](https://github.com/kiongahq/docs/commit/04d7682cae74bccdc4b148d2d27d691a0b811cda))
* **workspaces:** document canonical workbench, IDE and Langflow routes ([4da81ac](https://github.com/kiongahq/docs/commit/4da81ac60e469bbce12df5e8b5bbb5f044766009))


### Improvements

* **docs:** use supported theme navigation without HTML overrides ([3592dec](https://github.com/kiongahq/docs/commit/3592dec5534a9a9fc488e15a27fe7604f90def01))


### Build and dependencies

* **docs:** build the React interface before MkDocs sites ([f8e63ce](https://github.com/kiongahq/docs/commit/f8e63ce70238a687b31dca4af2b5e5f0807a5665))
* **ui:** establish the React documentation interface toolchain ([6317976](https://github.com/kiongahq/docs/commit/6317976bfc4deaf13542fd1a1c453e5b2ed72ad2))


### Automation

* **docs:** build and verify the React interface for Pages ([3fd4008](https://github.com/kiongahq/docs/commit/3fd4008413d228c7dd79b09504752daa418c1202))

## [1.1.0](https://github.com/kiongahq/docs/compare/v1.0.0...v1.1.0) (2026-10-23)


### New features

* **docs:** automate releases and add icon-led navigation and changelog ([6de8c8e](https://github.com/kiongahq/docs/commit/6de8c8efc5fc056ba38c5236d691dbe69ed9a2c6))
* **docs:** refresh navigation and add documentation assistant ([eccf86a](https://github.com/kiongahq/docs/commit/eccf86a3b5d1842212adc39c8552356aacd4829e))


### Fixes

* **docs:** keep release timeline and icon metadata lint clean ([8699191](https://github.com/kiongahq/docs/commit/86991912de89e92ebcb5d519cc0131846c22a3dc))
* **docs:** remove sidebar edge marker and raw icon text ([33f0771](https://github.com/kiongahq/docs/commit/33f0771a7ad68ef62e6241b04e3a85d18dee4fbc))

## 1.0.0 (2026-10-23)


### New features

* **docs:** automate releases and add icon-led navigation and changelog ([6de8c8e](https://github.com/kiongahq/docs/commit/6de8c8efc5fc056ba38c5236d691dbe69ed9a2c6))
* **docs:** refresh navigation and add documentation assistant ([eccf86a](https://github.com/kiongahq/docs/commit/eccf86a3b5d1842212adc39c8552356aacd4829e))


### Fixes

* **docs:** keep release timeline and icon metadata lint clean ([8699191](https://github.com/kiongahq/docs/commit/86991912de89e92ebcb5d519cc0131846c22a3dc))
