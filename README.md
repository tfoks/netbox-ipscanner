# Netbox-ipscanner
ip scan script for populating IPAM module in Netbox

# Usage
1. Add required modules (ipcalc and networkscan) in netbox environment by adding them in local_requirements.txt, something like:
```
sudo sh -c "echo 'ipcalc' >> /opt/netbox/local_requirements.txt"
sudo sh -c "echo 'networkscan' >> /opt/netbox/local_requirements.txt"
sudo /opt/netbox/upgrade.sh
sudo systemctl restart netbox netbox-rq
```
2. Copy the script in netbox script directory (usually /opt/netbox/netbox/scripts/).
3. Grant the users who should run the scanner the `extras.run_script` permission. No API token is needed: the script writes directly through Netbox's ORM. Note that Netbox does not check IP address permissions for changes made by a script, so anyone allowed to run it can add and change IP addresses through it.

That's all, you are ready to go :)

# What it does exactly?
1. Reads the prefixes in IPAM module and for each subnet makes a ping scan. By default all prefixes are scanned; optionally, pick one or more specific prefixes to scan from the "Prefixes" dropdown when running the script.
2. Every responding address is added into the ip address IPAM module with DNS resolution.
3. If an address exists in Netbox but is not pingable, it is marked as "Deprecated", if DNS resolution is changed then it's updated.
4. Subnets marked as "Reserved" are not scanned.
5. Addresses marked as "Reserved" or "DHCP" in Netbox keep that status regardless of ping result (never flipped to "Active" or "Deprecated"); their DNS name is still kept in sync.
6. Only IPv4 prefixes are scanned; IPv6 prefixes are skipped with a warning.
7. If "Commit changes" is unticked, the scan runs and logs what it would do, but Netbox rolls all changes back.
8. Changes appear in the changelog under the user who ran the script, and are checked against your `CUSTOM_VALIDATORS`. An address that fails validation is logged and skipped.
9. All prefixes are scanned first and the results are written afterwards, in a single transaction. If the run fails or hits the job timeout (`RQ_DEFAULT_TIMEOUT`, 300 seconds by default), nothing is saved. For large scans, pick fewer prefixes or raise the job timeout.
