# Online Models · MakerWorld

A plugin for [Vela Slicer.NET](https://github.com/blivenwei/VELA-SLICER). Browse, search and download models from MakerWorld on the Home page; downloads need a MakerWorld sign-in.

The release packages of Vela Slicer.NET already include this plugin. Use this repository for a newer version, or to put the plugin back after removing it.

## Install

1. Download `makerworld.library-<version>.zip` from this repository's **Releases** (right-hand side of the page).
2. In Vela Slicer.NET open the **plugin manager**, click the gear button (**More**), choose **Install plugin from disk…** and pick the zip.

Or by hand, from the source:

1. Download this repository (**Code → Download ZIP**) and unpack it.
2. In Vela Slicer.NET open the **plugin manager**, click the gear button (**More**) and choose **Open plugin folder**.
3. Create a folder named `makerworld.library` there and copy everything from this repository into it, so that you get `…\plugins\makerworld.library\plugin.json`. If a `makerworld.library` folder is already there, delete it first.
4. Restart Vela Slicer.NET. The plugin shows up in the plugin manager switched off; turn it on there.

The plugin folder is normally `%APPDATA%\Vela Slicer.NET\plugins`; with a `data_dir` folder next to the program (portable use) it is `data_dir\plugins`.

---

# 在线模型 · MakerWorld

[Vela Slicer.NET](https://github.com/blivenwei/VELA-SLICER) 的插件。在首页浏览、搜索、下载 MakerWorld 的模型；下载需要登录 MakerWorld。

Vela Slicer.NET 的安装包和绿色包已经带了这个插件。想换新版本、或者删掉后装回来时才需要这个仓库。

## 安装

1. 在本仓库页面右侧的 **Releases** 里下载 `makerworld.library-<版本>.zip`。
2. 在 Vela Slicer.NET 里打开**插件管理器**，点齿轮按钮（**更多**），选**从磁盘安装插件…**，选中这个 zip。

也可以从源码手动安装：

1. 下载这个仓库（**Code → Download ZIP**）并解压。
2. 在 Vela Slicer.NET 里打开**插件管理器**，点齿轮按钮（**更多**），选**打开插件文件夹**。
3. 在里面新建一个叫 `makerworld.library` 的文件夹，把仓库里的全部内容复制进去，复制后应是 `…\plugins\makerworld.library\plugin.json`。如果已经有 `makerworld.library` 文件夹，先删掉它。
4. 重启 Vela Slicer.NET。插件管理器里会出现这个插件，默认是关的，在那里打开即可。

插件文件夹一般是 `%APPDATA%\Vela Slicer.NET\plugins`；程序旁边有 `data_dir` 文件夹（绿色用法）时是 `data_dir\plugins`。
