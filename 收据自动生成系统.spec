# -*- mode: python ; coding: utf-8 -*-

# torch._dynamo.polyfills 的子模块通过 importlib.import_module() 动态加载，
# PyInstaller 的 collect_submodules() 无法自动发现（__init__.py 用 TYPE_CHECKING 避免循环导入），
# 必须手动列出。完整列表来自 torch/_dynamo/polyfills/loader.py 的 POLYFILLED_MODULE_NAMES
polyfills_hidden = [
    'torch._dynamo.polyfills._collections',
    'torch._dynamo.polyfills.builtins',
    'torch._dynamo.polyfills.functools',
    'torch._dynamo.polyfills.itertools',
    'torch._dynamo.polyfills.operator',
    'torch._dynamo.polyfills.os',
    'torch._dynamo.polyfills.struct',
    'torch._dynamo.polyfills.sys',
    'torch._dynamo.polyfills.fx',
    'torch._dynamo.polyfills.tensor',
    'torch._dynamo.polyfills.torch_c_nn',
    'torch._dynamo.polyfills.traceback',
    'torch._dynamo.polyfills.pytree',
    'torch._dynamo.polyfills.heapq',
]

a = Analysis(
    ['receipt_generator.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('C:/Users/ASUS/.workbuddy/binaries/python/versions/3.11.9/Lib/site-packages/rapidocr/default_models.yaml', 'rapidocr'),
        ('C:/Users/ASUS/.workbuddy/binaries/python/versions/3.11.9/Lib/site-packages/rapidocr/config.yaml', 'rapidocr'),
        ('C:/Users/ASUS/.workbuddy/binaries/python/versions/3.11.9/Lib/site-packages/cnocr/label_cn.txt', 'cnocr'),
        ('C:/Users/ASUS/.workbuddy/binaries/python/versions/3.11.9/Lib/site-packages/cnocr/label_number.txt', 'cnocr'),
    ],
    hiddenimports=['rapidocr', 'cnocr', 'cnstd', 'onnxruntime'] + polyfills_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='收据自动生成系统',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
