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
3. Create a token in Netbox webgui, then make it available as the `NETBOX_IPSCANNER_TOKEN` environment variable. Keeping the token out of the script itself means the script file has no secret to accidentally commit or share.

   1. Create `/opt/netbox/netbox.env` containing:

      ```env
      NETBOX_IPSCANNER_TOKEN=<your-token>
      ```

   2. Lock down its permissions, since it holds a secret:

      ```bash
      sudo chown netbox:netbox /opt/netbox/netbox.env
      sudo chmod 640 /opt/netbox/netbox.env
      ```

   3. Wire the file into both the web and worker services via a systemd drop-in override (needed on both: the web process imports the script just to list it in the Scripts UI, and netbox-rq is what actually runs it):

      ```bash
      sudo systemctl edit netbox.service
      sudo systemctl edit netbox-rq.service
      ```

      In each editor, add:

      ```ini
      [Service]
      EnvironmentFile=/opt/netbox/netbox.env
      ```

   4. Apply the changes:

      ```bash
      sudo systemctl daemon-reload
      sudo systemctl restart netbox netbox-rq
      ```
4. Replace 'https://your.netbox.address' with your server address in variable NETBOXURL @ line #6.

That's all, you are ready to go :)

# What it does exactly?
1. Reads the prefixes in IPAM module and for each subnet makes a ping scan. By default all prefixes are scanned; optionally, pick one or more specific prefixes to scan from the "Prefixes" dropdown when running the script.
2. Every responding address is added into the ip address IPAM module with DNS resolution.
3. If an address exists in Netbox but is not pingable, it is marked as "Deprecated", if DNS resolution is changed then it's updated.
4. Subnets marked as "Reserved" are not scanned.
5. Addresses marked as "Reserved" or "DHCP" in Netbox keep that status regardless of ping result (never flipped to "Active" or "Deprecated"); their DNS name is still kept in sync.
