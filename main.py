import sys
import base64
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QPushButton, QLabel, QFileDialog, 
                            QListWidget, QCheckBox, QGroupBox, QGridLayout, 
                            QComboBox, QSpinBox, QProgressBar, QMessageBox)

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QPixmap, QIcon
import os
from PIL import Image
import glob
import io
import os
try:
    from icon_rc import icon_data
    icon_available = True
except ImportError:
    icon_available = False
    print("警告: 无法导入icon_rc模块")
except Exception as e:
    icon_available = False
    print(f"加载图标资源时出错: {str(e)}")


class FileListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

class ConversionWorker(QThread):
    progress_updated = pyqtSignal(int)
    error_occurred = pyqtSignal(str)
    finished = pyqtSignal()
    request_overwrite = pyqtSignal(str, 'PyQt_PyObject')

    def __init__(self, files, output_path, sizes, filename_format, overwrite_strategy):
        super().__init__()
        self.files = files
        self.output_path = output_path
        self.sizes = sizes
        self.filename_format = filename_format
        self.overwrite_strategy = overwrite_strategy
        self.overwrite_reply = None

    def run(self):
        total = len(self.files)
        os.makedirs(self.output_path, exist_ok=True)
        for i, file_path in enumerate(self.files):
            try:
                img = Image.open(file_path)
                
                if img.mode != 'RGBA':
                    img = img.convert('RGBA')
                
                icons = []
                for size in self.sizes:
                    # 计算缩放比例，保持原图比例
                    original_width, original_height = img.size
                    ratio = min(size / original_width, size / original_height)
                    new_width = int(original_width * ratio)
                    new_height = int(original_height * ratio)

                    # 缩放图片
                    resized_img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

                    # 创建透明背景的新图像
                    new_img = Image.new('RGBA', (size, size), (0, 0, 0, 0))

                    # 计算粘贴位置（居中）
                    paste_x = (size - new_width) // 2
                    paste_y = (size - new_height) // 2

                    # 粘贴缩放后的图片到新图像
                    new_img.paste(resized_img, (paste_x, paste_y))
                    icons.append(new_img)
                
                # 应用文件名格式
                base_name = os.path.splitext(os.path.basename(file_path))[0]
                filename_format = self.filename_format
                output_filename = filename_format.replace("{original}", base_name)
                output_file = os.path.join(self.output_path, output_filename)
                
                # 处理覆盖策略
                if os.path.exists(output_file):
                    if self.overwrite_strategy == "跳过现有文件":
                        continue
                    elif self.overwrite_strategy == "询问用户":
                        # 通过信号在主线程询问用户
                        self.overwrite_reply = None
                        self.request_overwrite.emit(output_file, self.set_overwrite_reply)
                        # 等待回复
                        while self.overwrite_reply is None:
                            QThread.msleep(100)
                            QApplication.processEvents()
                        if not self.overwrite_reply:
                            continue
                
                icons[0].save(output_file, 'ICO', append_images=icons[1:], sizes=[(s, s) for s in self.sizes])
                
                progress = int(((i + 1) / total) * 100)
                self.progress_updated.emit(progress)
            except Exception as e:
                self.error_occurred.emit(f"处理文件 {file_path} 时出错: {str(e)}")
                continue
        
        self.finished.emit()

class ImageToIcoConverter(QMainWindow):
    def __init__(self):
        super().__init__()
        self.size_options = [16, 32, 48, 64, 128, 256]
        self.selected_sizes = [256]  # 默认选择的尺寸
        self.output_path = os.getcwd()
        self.initUI()
        self.selected_files = []
        self.output_path = os.path.join(os.path.expanduser("~"), "Desktop")

    def initUI(self):
        # 设置窗口标题和大小
        self.setWindowTitle('图片转ICO工具')
        self.setGeometry(300, 200, 520, 500)

        # 设置窗口图标
        if icon_available:
            try:
                icon_bytes = base64.b64decode(icon_data)
                pixmap = QPixmap()
                if pixmap.loadFromData(icon_bytes):
                    self.setWindowIcon(QIcon(pixmap))
                    print("窗口图标设置成功")
                else:
                    print("无法从Base64数据加载图标")
            except Exception as e:
                print(f"设置窗口图标时出错: {str(e)}")
        else:
            print("图标资源不可用，无法设置窗口图标")

        # 创建中心部件和主布局
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # 创建文件选择区域
        file_selection_group = QGroupBox("文件选择")
        file_layout = QVBoxLayout()

        # 文件选择按钮
        btn_layout = QHBoxLayout()
        self.btn_select = QPushButton('选择图片文件')
        self.btn_select.clicked.connect(self.select_files)
        self.btn_clear = QPushButton('清空列表')
        self.btn_clear.clicked.connect(self.clear_files)
        btn_layout.addWidget(self.btn_select)
        btn_layout.addWidget(self.btn_clear)

        # 文件列表
        self.file_list = QListWidget(self)

        file_layout.addLayout(btn_layout)
        file_layout.addWidget(QLabel("已选择文件:"))
        file_layout.addWidget(self.file_list)
        file_selection_group.setLayout(file_layout)

        # 创建设置区域
        settings_group = QGroupBox("转换设置")
        settings_layout = QGridLayout()

        # 尺寸选择
        settings_layout.addWidget(QLabel("选择ICO尺寸:"), 0, 0)
        size_layout = QHBoxLayout()
        self.size_checkboxes = {}
        for size in self.size_options:
            checkbox = QCheckBox(f"{size}x{size}")
            checkbox.setChecked(size in self.selected_sizes)
            checkbox.stateChanged.connect(self.update_selected_sizes)
            self.size_checkboxes[size] = checkbox
            size_layout.addWidget(checkbox)
        settings_layout.addLayout(size_layout, 0, 1)

        # 输出路径
        settings_layout.addWidget(QLabel("输出路径:"), 1, 0)
        path_layout = QHBoxLayout()
        self.txt_output_path = QLabel(self.output_path)
        self.btn_browse = QPushButton('浏览...')
        self.btn_browse.clicked.connect(self.browse_output_path)
        path_layout.addWidget(self.txt_output_path)
        path_layout.addWidget(self.btn_browse)
        settings_layout.addLayout(path_layout, 1, 1)

        # 文件名格式
        settings_layout.addWidget(QLabel("文件名格式:"), 2, 0)
        format_layout = QHBoxLayout()
        self.txt_filename_format = QComboBox()
        self.txt_filename_format.addItems(["app.ico", "{original}.ico", "{original}_icon.ico", "icon_{original}.ico"])
        self.txt_filename_format.setEditable(True)
        self.txt_filename_format.setCurrentText("app.ico")
        format_layout.addWidget(self.txt_filename_format)
        format_layout.addWidget(QLabel("{original} 表示原文件名"))
        settings_layout.addLayout(format_layout, 2, 1)

        # 覆盖策略
        settings_layout.addWidget(QLabel("覆盖策略:"), 3, 0)
        overwrite_layout = QHBoxLayout()
        self.cmb_overwrite = QComboBox()
        self.cmb_overwrite.addItems(["替换现有文件", "跳过现有文件", "询问用户"])
        overwrite_layout.addWidget(self.cmb_overwrite)
        settings_layout.addLayout(overwrite_layout, 3, 1)

        settings_group.setLayout(settings_layout)


        # 创建转换按钮和进度条
        action_layout = QHBoxLayout()
        self.btn_convert = QPushButton('开始转换')
        self.btn_convert.setStyleSheet("font-size: 14px; padding: 8px;")
        self.btn_convert.clicked.connect(self.start_conversion)
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        action_layout.addWidget(self.btn_convert)
        action_layout.addWidget(self.progress_bar)

        # 添加所有组件到主布局
        main_layout.addWidget(file_selection_group)
        main_layout.addWidget(settings_group)
        main_layout.addLayout(action_layout)

    def select_files(self):
        # 实现文件选择功能
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择图片文件", "", "图片文件 (*.png *.jpg *.jpeg *.gif *.webp)")
        if files:
            self.selected_files.extend(files)
            self.update_file_list()

    def update_file_list(self):
        # 更新文件列表显示
        self.file_list.clear()
        for file in self.selected_files:
            self.file_list.addItem(file)

    def clear_files(self):
        # 清空文件列表
        self.selected_files = []
        self.file_list.clear()


    def update_selected_sizes(self):
        # 更新选中的尺寸
        self.selected_sizes = [size for size, checkbox in self.size_checkboxes.items() if checkbox.isChecked()]

    def add_files(self, files):
        valid_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.webp')
        image_files = [f for f in files if f.lower().endswith(valid_extensions)]
        if image_files:
            self.selected_files.extend(image_files)
            self.update_file_list()


    def browse_output_path(self):
        # 浏览输出路径
        path = QFileDialog.getExistingDirectory(self, "选择输出文件夹", self.output_path)
        if path:
            self.output_path = path
            self.txt_output_path.setText(path)

    def update_progress(self, value):
        self.progress_bar.setValue(value)

    def conversion_finished(self):
        self.btn_convert.setEnabled(True)
        QMessageBox.information(self, "完成", "所有图片已成功转换为ICO文件！")
        self.progress_bar.setValue(0)


    def show_error(self, message):
        self.btn_convert.setEnabled(True)
        QMessageBox.critical(self, "错误", message)
        self.progress_bar.setValue(0)

    def start_conversion(self):
        if not self.selected_files:
            QMessageBox.warning(self, "警告", "请先选择图片文件")
            return

        if not self.selected_sizes:
            QMessageBox.warning(self, "警告", "请至少选择一个ICO尺寸")
            return

        # 禁用转换按钮并重置进度条
        self.btn_convert.setEnabled(False)
        self.progress_bar.setValue(0)

        # 获取当前设置
        filename_format = self.txt_filename_format.currentText()
        overwrite_strategy = self.cmb_overwrite.currentText()
        
        # 创建并启动工作线程
        self.worker = ConversionWorker(
            self.selected_files,
            self.output_path,
            self.selected_sizes,
            filename_format,
            overwrite_strategy
        )
        self.worker.progress_updated.connect(self.update_progress)
        self.worker.finished.connect(self.conversion_finished)
        self.worker.error_occurred.connect(self.show_error)
        self.worker.request_overwrite.connect(self.handle_overwrite_request)
        self.worker.start()

    def handle_overwrite_request(self, file_path, callback):
        reply = QMessageBox.question(
            self, "文件已存在",
            f"文件 {file_path} 已存在，是否替换?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        callback(reply == QMessageBox.Yes)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = ImageToIcoConverter()
    window.show()
    sys.exit(app.exec_())