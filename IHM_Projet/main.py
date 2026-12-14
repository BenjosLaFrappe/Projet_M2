import sys
from PySide6.QtWidgets import QApplication
from MainWindow import mainWindow
from NewMainWindow import TestMainWindow

app = QApplication(sys.argv)

#window = TestMainWindow()
#window.showMaximized()
window = mainWindow()
window.show()

sys.exit(app.exec())