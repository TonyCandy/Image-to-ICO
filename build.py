import os
import shutil
import subprocess
from pathlib import Path

# 清理之前的构建文件
def clean_build():
    for dir in ['build', 'dist', '__pycache__']:
        if os.path.exists(dir):
            shutil.rmtree(dir, ignore_errors=True)
    # 保留优化后的spec文件，注释掉删除指令
    # 保留优化后的spec文件，已注释删除逻辑
    # for file in ['image_to_ico.spec']:
    #     if os.path.exists(file):
    #         os.remove(file)

# 运行PyInstaller打包
def build_exe():
    # PyInstaller命令
    cmd = [
        'pyinstaller',
        'image_to_ico.spec'
    ]

    # 执行打包命令
    try:
        subprocess.run(cmd, check=True)
        print("打包成功！可执行文件位于 dist 目录下")
    except subprocess.CalledProcessError as e:
        print(f"打包失败: {e}")

if __name__ == '__main__':
    clean_build()
    build_exe()

    # 创建发布压缩包
    if os.path.exists('dist'):
        import zipfile
        with zipfile.ZipFile('image_to_ico_release.zip', 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk('dist'):
                for file in files:
                    zipf.write(os.path.join(root, file), arcname=file)
        print("发布压缩包已创建: image_to_ico_release.zip")