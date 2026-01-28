# iCloud Downloader

Personal project to download all photos and files from iCloud at once.

A script to download all your iCloud photos and organize them by year, designed to run on WSL (Windows Subsystem for Linux).

## Prerequisites

- WSL (Windows Subsystem for Linux) installed
- Python 3 with pip
- iCloud account with two-factor authentication enabled

## Installation

1. Open WSL (Ubuntu)

2. Clone the repository:
   ```bash
   cd ~
   git clone https://github.com/GabrielEliasMarcelo/icloud-downloader.git
   cd icloud-downloader
   ```

3. Grant execution permission:
   ```bash
   chmod +x download_icloud_photos.sh
   ```

## Usage

### Interactive Mode (Recommended)

```bash
./download_icloud_photos.sh
```

This will open a menu with the following options:
1. **Full installation** - Download + organize by year
2. **Authenticate only** - Set up iCloud credentials
3. **Download only** - Download photos without reorganizing
4. **Organize only** - Organize already downloaded photos
5. **Show statistics** - Display count by year
6. **Exit**

### Automatic Mode

```bash
./download_icloud_photos.sh --auto
```

Or with a predefined email:
```bash
ICLOUD_EMAIL=your@email.com ./download_icloud_photos.sh --auto
```

## Resulting Folder Structure

```
D:\Photos\ICloud\
├── 2016\
│   ├── IMG_0001.jpg
│   ├── IMG_0002.heic
│   └── ...
├── 2017\
│   └── ...
├── 2018\
│   └── ...
├── 2023\
│   └── ...
├── 2024\
│   └── ...
└── No_Date\
    └── (photos without date information)
```

## Two-Factor Authentication (2FA)

On the first run, you will need to:
1. Enter your iCloud email
2. Enter your password
3. Enter the 6-digit verification code sent to your Apple devices

## Custom Configuration

Edit the script to change:

```bash
DEST_DIR="/mnt/d/Photos/ICloud"       # Destination directory
TEMP_DIR="/tmp/icloud_photos_temp"     # Temporary directory
```

## Scheduled Execution (Cron)

To sync automatically, add to crontab:

```bash
crontab -e
```

Add the following line (runs daily at 3 AM):
```
0 3 * * * ICLOUD_EMAIL=your@email.com /path/to/download_icloud_photos.sh --auto >> /var/log/icloud_sync.log 2>&1
```

## Troubleshooting

### Authentication error
- Verify that the email is correct
- Confirm that two-factor authentication is enabled
- Try running option 2 (authenticate only) first

### icloudpd not found after installation
```bash
export PATH="$HOME/.local/bin:$PATH"
```

Add this line to your `~/.bashrc` to make it permanent.

### Permission denied on Windows directory
```bash
sudo mkdir -p /mnt/d/Photos/ICloud
sudo chown $USER:$USER /mnt/d/Photos/ICloud
```

### HEIC Photos
Photos in HEIC format are downloaded in their original format. To convert to JPEG, install:
```bash
sudo apt-get install libheif-examples
# Convert a file
heif-convert photo.heic photo.jpg
```

## Automatically Installed Dependencies

- `icloudpd` - iCloud download tool
- `exiftool` - EXIF metadata reader for photos

## Security

- Your credentials are stored locally in `~/.icloudpd/`
- The password is NOT saved in plain text
- Session cookies expire periodically

## License

MIT
