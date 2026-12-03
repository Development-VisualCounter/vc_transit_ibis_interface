import os
import sys
from shutil import rmtree

__ONE_FILE = True

top_name, exe_name = 'main.py', 'transitIBISInterface'
service_name = 'transitIBISInterface.service'

deployPath = '/home/' + exe_name + '/'
buildPath = '/home/root/'

name_cmd = ' --name {}'.format(exe_name)
deploy_path_cmd = ' --distpath "{}"'.format(deployPath)
build_path_cmd = ' --workpath "{}"'.format(buildPath)
top_name_cmd = '-y "{}"'.format(top_name)
one_file_cmd = ' --onefile' if __ONE_FILE else ''

datasource = [('./Protocol', 'Protocol'),
              ('./Corehandler', 'Corehandler'),
              ('./Config', 'Config'),
              ('./Utils', 'Utils')]
datasource_cmd = ''
for (src, dst) in datasource:
    datasource_cmd += ' --add-data "{}:{}"'.format(src, dst)

hidden_cmd = ' --hidden-import zeroconf'

exclude_cmd = (
    ' --exclude-module cryptography.hazmat.backends.commoncrypto'
    ' --exclude-module cryptography.hazmat.bindings.commoncrypto'
    ' --exclude-module tkinter'
    ' --exclude-module Tkinter'
    ' --exclude-module setuptools.msvc'
)

print('systemctl stop ' + service_name)
os.system('systemctl stop ' + service_name)

build_cmd = 'pyinstaller {}{}{}{}{}{}{}{}'.format(
    top_name_cmd, name_cmd, one_file_cmd, datasource_cmd, hidden_cmd, exclude_cmd, deploy_path_cmd, build_path_cmd)
print(build_cmd)
os.system(build_cmd)

rmtree(buildPath + exe_name)
os.mkdir(buildPath + exe_name)
