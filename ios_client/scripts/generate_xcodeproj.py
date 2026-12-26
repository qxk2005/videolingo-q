#!/usr/bin/env python3
"""生成规范的 VideoLingoRemote.xcodeproj（零第三方依赖，支持 App + UnitTest Target）。"""

import hashlib
import os


def oid(seed: str) -> str:
    return hashlib.sha1(seed.encode("utf-8")).hexdigest()[:24].upper()


def main():
    ios_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proj_dir = os.path.join(ios_root, "VideoLingoRemote.xcodeproj")
    os.makedirs(os.path.join(proj_dir, "xcshareddata", "xcschemes"), exist_ok=True)

    app_sources = [
        ("VideoLingoRemoteApp.swift", "VideoLingoRemoteApp.swift"),
        ("Models/RelayConfig.swift", "RelayConfig.swift"),
        ("Models/WorkspaceState.swift", "WorkspaceState.swift"),
        ("Models/RelayProtocol.swift", "RelayProtocol.swift"),
        ("Services/KeychainStore.swift", "KeychainStore.swift"),
        ("Services/AudioClipPlayer.swift", "AudioClipPlayer.swift"),
        ("Services/RelayClient.swift", "RelayClient.swift"),
        ("Views/RootTabView.swift", "RootTabView.swift"),
        ("Views/StudioDashboardView.swift", "StudioDashboardView.swift"),
        ("Views/StageDownloadView.swift", "StageDownloadView.swift"),
        ("Views/StageSubtitleView.swift", "StageSubtitleView.swift"),
        ("Views/StageDubbingView.swift", "StageDubbingView.swift"),
        ("Views/OneShotSheetView.swift", "OneShotSheetView.swift"),
        ("Views/LiveLogsView.swift", "LiveLogsView.swift"),
        ("Views/SettingsView.swift", "SettingsView.swift"),
        ("Views/QRScannerView.swift", "QRScannerView.swift"),
    ]
    test_sources = [
        ("RelayProtocolTests.swift", "RelayProtocolTests.swift"),
    ]

    # Fixed IDs
    proj_id = oid("PROJECT")
    main_grp = oid("MAIN_GROUP")
    app_grp = oid("APP_GROUP")
    models_grp = oid("MODELS_GROUP")
    services_grp = oid("SERVICES_GROUP")
    views_grp = oid("VIEWS_GROUP")
    tests_grp = oid("TESTS_GROUP")
    products_grp = oid("PRODUCTS_GROUP")

    app_target_id = oid("APP_TARGET")
    test_target_id = oid("TEST_TARGET")
    app_product_id = oid("APP_PRODUCT")
    test_product_id = oid("TEST_PRODUCT")
    assets_ref_id = oid("ASSETS_REF")
    assets_bf_id = oid("ASSETS_BF")
    info_plist_ref_id = oid("INFO_PLIST_REF")

    app_sources_phase = oid("APP_SOURCES_PHASE")
    app_resources_phase = oid("APP_RESOURCES_PHASE")
    app_frameworks_phase = oid("APP_FRAMEWORKS_PHASE")
    test_sources_phase = oid("TEST_SOURCES_PHASE")
    test_resources_phase = oid("TEST_RESOURCES_PHASE")
    test_frameworks_phase = oid("TEST_FRAMEWORKS_PHASE")

    target_dep_id = oid("TEST_DEP")
    proxy_id = oid("CONTAINER_PROXY")

    proj_cfg_list = oid("PROJ_CFG_LIST")
    proj_debug = oid("PROJ_DEBUG")
    proj_release = oid("PROJ_RELEASE")
    app_cfg_list = oid("APP_CFG_LIST")
    app_debug = oid("APP_DEBUG")
    app_release = oid("APP_RELEASE")
    test_cfg_list = oid("TEST_CFG_LIST")
    test_debug = oid("TEST_DEBUG")
    test_release = oid("TEST_RELEASE")

    build_files = [f"\t\t{assets_bf_id} /* Assets.xcassets in Resources */ = {{isa = PBXBuildFile; fileRef = {assets_ref_id} /* Assets.xcassets */; }};"]
    file_refs = [
        f"\t\t{app_product_id} /* VideoLingoRemote.app */ = {{isa = PBXFileReference; explicitFileType = wrapper.application; includeInIndex = 0; path = VideoLingoRemote.app; sourceTree = BUILT_PRODUCTS_DIR; }};",
        f"\t\t{test_product_id} /* VideoLingoRemoteTests.xctest */ = {{isa = PBXFileReference; explicitFileType = wrapper.cfbundle; includeInIndex = 0; path = VideoLingoRemoteTests.xctest; sourceTree = BUILT_PRODUCTS_DIR; }};",
        f"\t\t{assets_ref_id} /* Assets.xcassets */ = {{isa = PBXFileReference; lastKnownFileType = folder.assetcatalog; path = Assets.xcassets; sourceTree = \"<group>\"; }};",
        f"\t\t{info_plist_ref_id} /* Info.plist */ = {{isa = PBXFileReference; lastKnownFileType = text.plist.xml; path = Info.plist; sourceTree = \"<group>\"; }};",
    ]

    app_source_bf_ids = []
    test_source_bf_ids = []
    app_root_refs = [assets_ref_id, info_plist_ref_id]
    models_refs, services_refs, views_refs = [], [], []
    test_refs = []

    for rel, name in app_sources:
        fr = oid(f"FR_APP_{rel}")
        bf = oid(f"BF_APP_{rel}")
        file_refs.append(f"\t\t{fr} /* {name} */ = {{isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = {name}; sourceTree = \"<group>\"; }};")
        build_files.append(f"\t\t{bf} /* {name} in Sources */ = {{isa = PBXBuildFile; fileRef = {fr} /* {name} */; }};")
        app_source_bf_ids.append((bf, name))
        if rel.startswith("Models/"):
            models_refs.append(fr)
        elif rel.startswith("Services/"):
            services_refs.append(fr)
        elif rel.startswith("Views/"):
            views_refs.append(fr)
        else:
            app_root_refs.append(fr)

    for rel, name in test_sources:
        fr = oid(f"FR_TEST_{rel}")
        bf = oid(f"BF_TEST_{rel}")
        file_refs.append(f"\t\t{fr} /* {name} */ = {{isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = {name}; sourceTree = \"<group>\"; }};")
        build_files.append(f"\t\t{bf} /* {name} in Sources */ = {{isa = PBXBuildFile; fileRef = {fr} /* {name} */; }};")
        test_source_bf_ids.append((bf, name))
        test_refs.append(fr)

    def fmt_children(ids):
        return "\n".join(f"\t\t\t\t{i}," for i in ids)

    app_sources_entries = "\n".join(f"\t\t\t\t{bf} /* {name} in Sources */," for bf, name in app_source_bf_ids)
    test_sources_entries = "\n".join(f"\t\t\t\t{bf} /* {name} in Sources */," for bf, name in test_source_bf_ids)

    pbx = f"""// !$*UTF8*$!
{{
	archiveVersion = 1;
	classes = {{
	}};
	objectVersion = 56;
	objects = {{

/* Begin PBXBuildFile section */
{chr(10).join(build_files)}
/* End PBXBuildFile section */

/* Begin PBXContainerItemProxy section */
		{proxy_id} /* PBXContainerItemProxy */ = {{
			isa = PBXContainerItemProxy;
			containerPortal = {proj_id} /* Project object */;
			proxyType = 1;
			remoteGlobalIDString = {app_target_id};
			remoteInfo = VideoLingoRemote;
		}};
/* End PBXContainerItemProxy section */

/* Begin PBXFileReference section */
{chr(10).join(file_refs)}
/* End PBXFileReference section */

/* Begin PBXFrameworksBuildPhase section */
		{app_frameworks_phase} /* Frameworks */ = {{
			isa = PBXFrameworksBuildPhase;
			buildActionMask = 2147483647;
			files = (
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
		{test_frameworks_phase} /* Frameworks */ = {{
			isa = PBXFrameworksBuildPhase;
			buildActionMask = 2147483647;
			files = (
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXFrameworksBuildPhase section */

/* Begin PBXGroup section */
		{main_grp} = {{
			isa = PBXGroup;
			children = (
				{app_grp} /* VideoLingoRemote */,
				{tests_grp} /* VideoLingoRemoteTests */,
				{products_grp} /* Products */,
			);
			sourceTree = "<group>";
		}};
		{app_grp} /* VideoLingoRemote */ = {{
			isa = PBXGroup;
			children = (
{fmt_children(app_root_refs + [models_grp, services_grp, views_grp])}
			);
			path = VideoLingoRemote;
			sourceTree = "<group>";
		}};
		{models_grp} /* Models */ = {{
			isa = PBXGroup;
			children = (
{fmt_children(models_refs)}
			);
			path = Models;
			sourceTree = "<group>";
		}};
		{services_grp} /* Services */ = {{
			isa = PBXGroup;
			children = (
{fmt_children(services_refs)}
			);
			path = Services;
			sourceTree = "<group>";
		}};
		{views_grp} /* Views */ = {{
			isa = PBXGroup;
			children = (
{fmt_children(views_refs)}
			);
			path = Views;
			sourceTree = "<group>";
		}};
		{tests_grp} /* VideoLingoRemoteTests */ = {{
			isa = PBXGroup;
			children = (
{fmt_children(test_refs)}
			);
			path = VideoLingoRemoteTests;
			sourceTree = "<group>";
		}};
		{products_grp} /* Products */ = {{
			isa = PBXGroup;
			children = (
				{app_product_id} /* VideoLingoRemote.app */,
				{test_product_id} /* VideoLingoRemoteTests.xctest */,
			);
			name = Products;
			sourceTree = "<group>";
		}};
/* End PBXGroup section */

/* Begin PBXNativeTarget section */
		{app_target_id} /* VideoLingoRemote */ = {{
			isa = PBXNativeTarget;
			buildConfigurationList = {app_cfg_list} /* Build configuration list for PBXNativeTarget "VideoLingoRemote" */;
			buildPhases = (
				{app_sources_phase} /* Sources */,
				{app_frameworks_phase} /* Frameworks */,
				{app_resources_phase} /* Resources */,
			);
			buildRules = (
			);
			dependencies = (
			);
			name = VideoLingoRemote;
			productName = VideoLingoRemote;
			productReference = {app_product_id} /* VideoLingoRemote.app */;
			productType = "com.apple.product-type.application";
		}};
		{test_target_id} /* VideoLingoRemoteTests */ = {{
			isa = PBXNativeTarget;
			buildConfigurationList = {test_cfg_list} /* Build configuration list for PBXNativeTarget "VideoLingoRemoteTests" */;
			buildPhases = (
				{test_sources_phase} /* Sources */,
				{test_frameworks_phase} /* Frameworks */,
				{test_resources_phase} /* Resources */,
			);
			buildRules = (
			);
			dependencies = (
				{target_dep_id} /* PBXTargetDependency */,
			);
			name = VideoLingoRemoteTests;
			productName = VideoLingoRemoteTests;
			productReference = {test_product_id} /* VideoLingoRemoteTests.xctest */;
			productType = "com.apple.product-type.bundle.unit-test";
		}};
/* End PBXNativeTarget section */

/* Begin PBXProject section */
		{proj_id} /* Project object */ = {{
			isa = PBXProject;
			attributes = {{
				BuildIndependentTargetsInParallel = 1;
				LastSwiftUpdateCheck = 1600;
				LastUpgradeCheck = 1600;
				TargetAttributes = {{
					{app_target_id} = {{
						CreatedOnToolsVersion = 16.0;
					}};
					{test_target_id} = {{
						CreatedOnToolsVersion = 16.0;
						TestTargetID = {app_target_id};
					}};
				}};
			}};
			buildConfigurationList = {proj_cfg_list} /* Build configuration list for PBXProject "VideoLingoRemote" */;
			compatibilityVersion = "Xcode 14.0";
			developmentRegion = zh-Hans;
			hasScannedForEncodings = 0;
			knownRegions = (
				en,
				"zh-Hans",
				Base,
			);
			mainGroup = {main_grp};
			productRefGroup = {products_grp} /* Products */;
			projectDirPath = "";
			projectRoot = "";
			targets = (
				{app_target_id} /* VideoLingoRemote */,
				{test_target_id} /* VideoLingoRemoteTests */,
			);
		}};
/* End PBXProject section */

/* Begin PBXResourcesBuildPhase section */
		{app_resources_phase} /* Resources */ = {{
			isa = PBXResourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
				{assets_bf_id} /* Assets.xcassets in Resources */,
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
		{test_resources_phase} /* Resources */ = {{
			isa = PBXResourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXResourcesBuildPhase section */

/* Begin PBXSourcesBuildPhase section */
		{app_sources_phase} /* Sources */ = {{
			isa = PBXSourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
{app_sources_entries}
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
		{test_sources_phase} /* Sources */ = {{
			isa = PBXSourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
{test_sources_entries}
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXSourcesBuildPhase section */

/* Begin PBXTargetDependency section */
		{target_dep_id} /* PBXTargetDependency */ = {{
			isa = PBXTargetDependency;
			target = {app_target_id} /* VideoLingoRemote */;
			targetProxy = {proxy_id} /* PBXContainerItemProxy */;
		}};
/* End PBXTargetDependency section */

/* Begin XCBuildConfiguration section */
		{proj_debug} /* Debug */ = {{
			isa = XCBuildConfiguration;
			buildSettings = {{
				ALWAYS_SEARCH_USER_PATHS = NO;
				CLANG_ENABLE_MODULES = YES;
				COPY_PHASE_STRIP = NO;
				DEBUG_INFORMATION_FORMAT = dwarf;
				ENABLE_STRICT_OBJC_MSGSEND = YES;
				ENABLE_TESTABILITY = YES;
				GCC_OPTIMIZATION_LEVEL = 0;
				IPHONEOS_DEPLOYMENT_TARGET = 17.0;
				ONLY_ACTIVE_ARCH = YES;
				SDKROOT = iphoneos;
				SWIFT_ACTIVE_COMPILATION_CONDITIONS = "DEBUG $(inherited)";
				SWIFT_OPTIMIZATION_LEVEL = "-Onone";
			}};
			name = Debug;
		}};
		{proj_release} /* Release */ = {{
			isa = XCBuildConfiguration;
			buildSettings = {{
				ALWAYS_SEARCH_USER_PATHS = NO;
				CLANG_ENABLE_MODULES = YES;
				COPY_PHASE_STRIP = NO;
				DEBUG_INFORMATION_FORMAT = "dwarf-with-dsym";
				ENABLE_NS_ASSERTIONS = NO;
				ENABLE_STRICT_OBJC_MSGSEND = YES;
				IPHONEOS_DEPLOYMENT_TARGET = 17.0;
				SDKROOT = iphoneos;
				SWIFT_COMPILATION_MODE = wholemodule;
				VALIDATE_PRODUCT = YES;
			}};
			name = Release;
		}};
		{app_debug} /* Debug */ = {{
			isa = XCBuildConfiguration;
			buildSettings = {{
				ASSETCATALOG_COMPILER_APPICON_NAME = AppIcon;
				ASSETCATALOG_COMPILER_GLOBAL_ACCENT_COLOR_NAME = AccentColor;
				CODE_SIGN_STYLE = Automatic;
				CURRENT_PROJECT_VERSION = 3;
				DEVELOPMENT_TEAM = 35AMNH67V8;
				GENERATE_INFOPLIST_FILE = NO;
				INFOPLIST_FILE = VideoLingoRemote/Info.plist;
				IPHONEOS_DEPLOYMENT_TARGET = 17.0;
				LD_RUNPATH_SEARCH_PATHS = (
					"$(inherited)",
					"@executable_path/Frameworks",
				);
				MARKETING_VERSION = 1.0.0;
				PRODUCT_BUNDLE_IDENTIFIER = com.qxk2005.videolingo.remote;
				PRODUCT_NAME = "$(TARGET_NAME)";
				SUPPORTED_PLATFORMS = "iphoneos iphonesimulator";
				SUPPORTS_MACCATALYST = NO;
				SWIFT_EMIT_LOC_STRINGS = YES;
				SWIFT_VERSION = 5.0;
				TARGETED_DEVICE_FAMILY = "1,2";
			}};
			name = Debug;
		}};
		{app_release} /* Release */ = {{
			isa = XCBuildConfiguration;
			buildSettings = {{
				ASSETCATALOG_COMPILER_APPICON_NAME = AppIcon;
				ASSETCATALOG_COMPILER_GLOBAL_ACCENT_COLOR_NAME = AccentColor;
				CODE_SIGN_STYLE = Automatic;
				CURRENT_PROJECT_VERSION = 3;
				DEVELOPMENT_TEAM = 35AMNH67V8;
				GENERATE_INFOPLIST_FILE = NO;
				INFOPLIST_FILE = VideoLingoRemote/Info.plist;
				IPHONEOS_DEPLOYMENT_TARGET = 17.0;
				LD_RUNPATH_SEARCH_PATHS = (
					"$(inherited)",
					"@executable_path/Frameworks",
				);
				MARKETING_VERSION = 1.0.0;
				PRODUCT_BUNDLE_IDENTIFIER = com.qxk2005.videolingo.remote;
				PRODUCT_NAME = "$(TARGET_NAME)";
				SUPPORTED_PLATFORMS = "iphoneos iphonesimulator";
				SUPPORTS_MACCATALYST = NO;
				SWIFT_EMIT_LOC_STRINGS = YES;
				SWIFT_VERSION = 5.0;
				TARGETED_DEVICE_FAMILY = "1,2";
			}};
			name = Release;
		}};
		{test_debug} /* Debug */ = {{
			isa = XCBuildConfiguration;
			buildSettings = {{
				BUNDLE_LOADER = "$(TEST_HOST)";
				CODE_SIGN_STYLE = Automatic;
				CURRENT_PROJECT_VERSION = 3;
				DEVELOPMENT_TEAM = 35AMNH67V8;
				GENERATE_INFOPLIST_FILE = YES;
				IPHONEOS_DEPLOYMENT_TARGET = 17.0;
				MARKETING_VERSION = 1.0.0;
				PRODUCT_BUNDLE_IDENTIFIER = com.qxk2005.videolingo.remote.tests;
				PRODUCT_NAME = "$(TARGET_NAME)";
				SWIFT_VERSION = 5.0;
				TARGETED_DEVICE_FAMILY = "1,2";
				TEST_HOST = "$(BUILT_PRODUCTS_DIR)/VideoLingoRemote.app/$(BUNDLE_EXECUTABLE_FOLDER_PATH)/VideoLingoRemote";
			}};
			name = Debug;
		}};
		{test_release} /* Release */ = {{
			isa = XCBuildConfiguration;
			buildSettings = {{
				BUNDLE_LOADER = "$(TEST_HOST)";
				CODE_SIGN_STYLE = Automatic;
				CURRENT_PROJECT_VERSION = 3;
				DEVELOPMENT_TEAM = 35AMNH67V8;
				GENERATE_INFOPLIST_FILE = YES;
				IPHONEOS_DEPLOYMENT_TARGET = 17.0;
				MARKETING_VERSION = 1.0.0;
				PRODUCT_BUNDLE_IDENTIFIER = com.qxk2005.videolingo.remote.tests;
				PRODUCT_NAME = "$(TARGET_NAME)";
				SWIFT_VERSION = 5.0;
				TARGETED_DEVICE_FAMILY = "1,2";
				TEST_HOST = "$(BUILT_PRODUCTS_DIR)/VideoLingoRemote.app/$(BUNDLE_EXECUTABLE_FOLDER_PATH)/VideoLingoRemote";
			}};
			name = Release;
		}};
/* End XCBuildConfiguration section */

/* Begin XCConfigurationList section */
		{proj_cfg_list} /* Build configuration list for PBXProject "VideoLingoRemote" */ = {{
			isa = XCConfigurationList;
			buildConfigurations = (
				{proj_debug} /* Debug */,
				{proj_release} /* Release */,
			);
			defaultConfigurationIsVisible = 0;
			defaultConfigurationName = Release;
		}};
		{app_cfg_list} /* Build configuration list for PBXNativeTarget "VideoLingoRemote" */ = {{
			isa = XCConfigurationList;
			buildConfigurations = (
				{app_debug} /* Debug */,
				{app_release} /* Release */,
			);
			defaultConfigurationIsVisible = 0;
			defaultConfigurationName = Release;
		}};
		{test_cfg_list} /* Build configuration list for PBXNativeTarget "VideoLingoRemoteTests" */ = {{
			isa = XCConfigurationList;
			buildConfigurations = (
				{test_debug} /* Debug */,
				{test_release} /* Release */,
			);
			defaultConfigurationIsVisible = 0;
			defaultConfigurationName = Release;
		}};
/* End XCConfigurationList section */
	}};
	rootObject = {proj_id} /* Project object */;
}}
"""
    with open(os.path.join(proj_dir, "project.pbxproj"), "w", encoding="utf-8") as f:
        f.write(pbx)

    scheme_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Scheme
   LastUpgradeVersion = "1600"
   version = "1.7">
   <BuildAction
      parallelizeBuildables = "YES"
      buildImplicitDependencies = "YES">
      <BuildActionEntries>
         <BuildActionEntry
            buildForTesting = "YES"
            buildForRunning = "YES"
            buildForProfiling = "YES"
            buildForArchiving = "YES"
            buildForAnalyzing = "YES">
            <BuildableReference
               BuildableIdentifier = "primary"
               BlueprintIdentifier = "{app_target_id}"
               BuildableName = "VideoLingoRemote.app"
               BlueprintName = "VideoLingoRemote"
               ReferencedContainer = "container:VideoLingoRemote.xcodeproj">
            </BuildableReference>
         </BuildActionEntry>
      </BuildActionEntries>
   </BuildAction>
   <TestAction
      buildConfiguration = "Debug"
      selectedDebuggerIdentifier = "Xcode.DebuggerFoundation.Debugger.LLDB"
      selectedLauncherIdentifier = "Xcode.DebuggerFoundation.Launcher.LLDB"
      shouldUseLaunchSchemeArgsEnv = "YES">
      <Testables>
         <TestableReference
            skipped = "NO">
            <BuildableReference
               BuildableIdentifier = "primary"
               BlueprintIdentifier = "{test_target_id}"
               BuildableName = "VideoLingoRemoteTests.xctest"
               BlueprintName = "VideoLingoRemoteTests"
               ReferencedContainer = "container:VideoLingoRemote.xcodeproj">
            </BuildableReference>
         </TestableReference>
      </Testables>
   </TestAction>
   <LaunchAction
      buildConfiguration = "Debug"
      selectedDebuggerIdentifier = "Xcode.DebuggerFoundation.Debugger.LLDB"
      selectedLauncherIdentifier = "Xcode.DebuggerFoundation.Launcher.LLDB"
      launchStyle = "0"
      useCustomWorkingDirectory = "NO"
      ignoresPersistentStateOnLaunch = "NO"
      debugDocumentVersioning = "YES"
      debugServiceExtension = "internal"
      allowLocationSimulation = "YES">
      <BuildableProductRunnable
         runnableDebuggingMode = "0">
         <BuildableReference
            BuildableIdentifier = "primary"
            BlueprintIdentifier = "{app_target_id}"
            BuildableName = "VideoLingoRemote.app"
            BlueprintName = "VideoLingoRemote"
            ReferencedContainer = "container:VideoLingoRemote.xcodeproj">
         </BuildableReference>
      </BuildableProductRunnable>
   </LaunchAction>
   <ProfileAction
      buildConfiguration = "Release"
      shouldUseLaunchSchemeArgsEnv = "YES"
      savedToolIdentifier = ""
      useCustomWorkingDirectory = "NO"
      debugDocumentVersioning = "YES">
      <BuildableProductRunnable
         runnableDebuggingMode = "0">
         <BuildableReference
            BuildableIdentifier = "primary"
            BlueprintIdentifier = "{app_target_id}"
            BuildableName = "VideoLingoRemote.app"
            BlueprintName = "VideoLingoRemote"
            ReferencedContainer = "container:VideoLingoRemote.xcodeproj">
         </BuildableReference>
      </BuildableProductRunnable>
   </ProfileAction>
   <ArchiveAction
      buildConfiguration = "Release"
      revealArchiveInOrganizer = "YES">
   </ArchiveAction>
</Scheme>
"""
    with open(
        os.path.join(proj_dir, "xcshareddata", "xcschemes", "VideoLingoRemote.xcscheme"),
        "w",
        encoding="utf-8",
    ) as f:
        f.write(scheme_xml)

    print("Generated VideoLingoRemote.xcodeproj successfully.")


if __name__ == "__main__":
    main()
