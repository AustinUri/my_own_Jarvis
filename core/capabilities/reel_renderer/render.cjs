const fs = require('node:fs/promises');
const path = require('node:path');
const {createRequire} = require('node:module');

async function main() {
    const [dependencies, publicDir, propsPath, output] = process.argv.slice(2);
    const load = createRequire(path.join(dependencies, 'package.json'));
    const {bundle} = load('@remotion/bundler');
    const {ensureBrowser, selectComposition, renderMedia} = load('@remotion/renderer');
    if (process.argv[3] === '--install-browser') {
        await ensureBrowser();
        return;
    }
    const inputProps = JSON.parse(await fs.readFile(propsPath, 'utf8'));
    const serveUrl = await bundle({
        entryPoint: path.join(__dirname, 'composition.jsx'),
        outDir: path.join(path.dirname(output), 'remotion-bundle'),
        publicDir,
        webpackOverride: (config) => ({
            ...config,
            resolve: {...config.resolve, modules: [path.join(dependencies, 'node_modules'), 'node_modules']},
        }),
    });
    const composition = await selectComposition({serveUrl, id: 'JarvisReel', inputProps});
    await renderMedia({
        composition, serveUrl, inputProps, outputLocation: output,
        codec: 'h264', audioCodec: 'aac', pixelFormat: 'yuv420p',
        concurrency: 2, isProduction: false, licenseKey: 'free-license',
        overwrite: false,
    });
}

main().catch((error) => { console.error(error.message); process.exitCode = 1; });
