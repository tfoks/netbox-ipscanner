# Netbox-ipscanner
ip scan script for populating IPAM module in Netbox

# Usage
1. Add required modules (ipcalc and networkscan) in netbox environment by adding them in local_requirements.txt, something like:
```
sudo sh -c "echo 'ipcalc' >> /opt/netbox/local_requirements.txt"
sudo sh -c "echo 'networkscan' >> /opt/netbox/local_requirements.txt"
sudo sh -c "echo 'pynetbox' >> /opt/netbox/local_requirements.txt"
sudo /opt/netbox/upgrade.sh
sudo systemctl restart netbox netbox-rq
```
2. Copy the script in netbox script directory (usually /opt/netbox/netbox/scripts/).
3. Create a token in Netbox webgui and set it as the `NETBOX_IPSCANNER_TOKEN` environment variable for the netbox-rq service (e.g. add `NETBOX_IPSCANNER_TOKEN=<your-token>` to `/opt/netbox/netbox.env` or the systemd `EnvironmentFile` used by netbox-rq), then `sudo systemctl restart netbox-rq`. Keeping the token out of the script itself means the script file has no secret to accidentally commit or share.
4. Replace 'https://your.netbox.address' with your server address in variable NETBOXURL @ line #6.

That's all, you are ready to go :)

# What it does exactly?
1. Reads the prefixes in IPAM module and for each subnet makes a ping scan. By default all prefixes are scanned; optionally, pick one or more specific prefixes to scan from the "Prefixes" dropdown when running the script.
2. Every responding address is added into the ip address IPAM module with DNS resolution.
4. If an address exists in Netbox but is not pingable, it is marked as "Deprecated", if DNS resolution is changed then it's updated.
5. Subnets marked as "Reserved" are not scanned.
