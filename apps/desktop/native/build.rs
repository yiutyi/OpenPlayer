fn main() {
    #[cfg(target_os = "macos")]
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("macos")
        && std::env::var("CARGO_CFG_TARGET_ARCH").as_deref() == Ok("aarch64")
    {
        let source = "src/player/isolation/software/apple.m";
        println!("cargo:rerun-if-changed={source}");
        cc::Build::new()
            .file(source)
            .flag("-fobjc-arc")
            .flag("-Wno-deprecated-declarations")
            .compile("openplayer_surface");
        for framework in ["Foundation", "Metal", "IOSurface", "CoreVideo", "OpenGL"] {
            println!("cargo:rustc-link-lib=framework={framework}");
        }
        println!("cargo:rustc-link-lib=bsm");
    }
    // Check the *target* OS, not `cfg(windows)`: when cross-compiling for
    // Windows from another host (e.g. Linux + mingw-w64) the build script runs
    // on the host, but the icon / manifest / version resources still need to
    // be embedded. `embed-resource` picks `*-windres` for `*-windows-gnu`.
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows") {
        embed_windows_resources();
    }
}

fn embed_windows_resources() {
    use std::{env, fs, path::PathBuf};

    let project = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap());
    let output = PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("openplayer.rc");
    let icon = project.join("icons/icon.ico");
    let manifest = project.join("windows-player.manifest");
    let version = env!("CARGO_PKG_VERSION");
    let numbers = format!(
        "{},{},{},0",
        env!("CARGO_PKG_VERSION_MAJOR"),
        env!("CARGO_PKG_VERSION_MINOR"),
        env!("CARGO_PKG_VERSION_PATCH")
    );
    println!("cargo:rerun-if-changed={}", icon.display());
    println!("cargo:rerun-if-changed={}", manifest.display());
    let icon = icon.to_string_lossy().replace('\\', "/");
    let manifest = manifest.to_string_lossy().replace('\\', "/");
    let resource = format!(
        r#"
1 ICON "{icon}"
1 24 "{manifest}"
1 VERSIONINFO
 FILEVERSION {numbers}
 PRODUCTVERSION {numbers}
 FILEOS 0x40004
 FILETYPE 1
BEGIN
    BLOCK "StringFileInfo"
    BEGIN
        BLOCK "040904B0"
        BEGIN
            VALUE "FileDescription", "OpenPlayer\0"
            VALUE "ProductName", "OpenPlayer\0"
            VALUE "FileVersion", "{version}\0"
            VALUE "ProductVersion", "{version}\0"
        END
    END
    BLOCK "VarFileInfo"
    BEGIN
        VALUE "Translation", 0x0409, 1200
    END
END
"#
    );
    fs::write(&output, resource).expect("failed to write OpenPlayer Windows resources");
    // GPUI links Common Controls v6 even in the lib test harness. Its
    // activation context must be present before Windows resolves imports.
    // On Windows hosts embed-resource (a cfg(windows) build-dependency) does
    // the work. When cross-compiling on another host, drive the target's
    // `windres` directly so the manifest/icon still end up in the binary.
    #[cfg(windows)]
    embed_resource::compile_for_everything(output, embed_resource::NONE)
        .manifest_required()
        .expect("failed to embed OpenPlayer Windows resources");
    #[cfg(not(windows))]
    compile_with_windres(&output);
}

#[cfg(not(windows))]
fn compile_with_windres(rc_file: &std::path::Path) {
    use std::process::Command;

    let out_dir = rc_file.parent().unwrap();
    let object = out_dir.join("openplayer-resources.o");
    let target = std::env::var("TARGET").unwrap_or_default();
    let candidates: Vec<String> = [
        std::env::var("RC").ok(),
        std::env::var(format!("RC_{}", target)).ok(),
        std::env::var(format!("RC_{}", target.replace('-', "_"))).ok(),
        Some(format!("{target}-windres")),
        Some("x86_64-w64-mingw32-windres".to_string()),
        Some("windres".to_string()),
    ]
    .into_iter()
    .flatten()
    .collect();
    let mut last_error = None;
    for tool in &candidates {
        match Command::new(tool)
            .arg("-O")
            .arg("coff")
            .arg("-i")
            .arg(rc_file)
            .arg("-o")
            .arg(&object)
            .output()
        {
            Ok(result) if result.status.success() => {
                println!("cargo:rerun-if-changed={}", object.display());
                println!("cargo:rustc-link-arg={}", object.display());
                return;
            }
            Ok(result) => {
                last_error = Some(format!(
                    "{tool} failed: {}",
                    String::from_utf8_lossy(&result.stderr)
                ));
            }
            Err(error) => last_error = Some(format!("{tool}: {error}")),
        }
    }
    panic!(
        "failed to compile OpenPlayer Windows resources with windres: {}",
        last_error.unwrap_or_else(|| "no windres candidate".to_string())
    );
}
