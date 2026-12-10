import ipaddress, networkscan, socket
from django.core.exceptions import ValidationError
from django.db import transaction
from extras.scripts import Script, MultiObjectVar
from ipam.choices import IPAddressStatusChoices, PrefixStatusChoices
from ipam.models import IPAddress, Prefix
from utilities.exceptions import AbortRequest

# statuses this script must never overwrite
PROTECTED_STATUSES = (IPAddressStatusChoices.STATUS_RESERVED, IPAddressStatusChoices.STATUS_DHCP)


def reverse_lookup(ip):
    '''
    Mini function that does DNS reverse lookup with controlled failure
    '''
    try:
        return socket.gethostbyaddr(ip)[0]
    except Exception:
        return '' # fails gracefully


class IpScan(Script):
    class Meta:
        name = "IP Scanner"
        description = "Scans available prefixes and updates ip addresses in IPAM Module"

    prefixes = MultiObjectVar(
        model=Prefix,
        required=False,
        description="Prefixes to scan. Leave empty to scan all prefixes (except those marked Reserved)."
    )

    def save_address(self, ip, **changes):
        '''
        Apply changes to an IPAddress and save it. Returns False (and logs why) if NetBox rejects them.
        '''
        if ip.pk:
            ip.snapshot() # record the "before" state for the changelog
        original = {field: getattr(ip, field) for field in changes}
        for field, value in changes.items():
            setattr(ip, field, value)
        try:
            with transaction.atomic(): # savepoint, so one rejected address doesn't break the whole run
                ip.full_clean() # save() alone would skip validation, including CUSTOM_VALIDATORS
                ip.save()
        except (ValidationError, AbortRequest) as e:
            reason = '; '.join(e.messages) if isinstance(e, ValidationError) else e.message
            self.log_failure(f'Saving {ip} ({changes}) FAILED: {reason}')
            for field, value in original.items(): # don't let a later save write the rejected values
                setattr(ip, field, value)
            return False
        return True

    def run(self, data, commit):
        # All writes go through the ORM, inside the transaction NetBox wraps around run(). NetBox rolls
        # it back when "Commit changes" is unticked, so there is no need to check commit here.

        # Scan everything before writing anything, so no rows stay locked while waiting for pings and DNS
        results = [] # (prefix, network, {ip: dns name} of the hosts found)
        for prefix in data.get('prefixes') or Prefix.objects.all(): # nothing picked: scan everything
            if prefix.status == PrefixStatusChoices.STATUS_RESERVED: # Do not scan reserved subnets
                self.log_warning(f"Scan of {prefix} NOT done (is Reserved)")
                continue
            if prefix.prefix.version != 4:
                self.log_warning(f"Scan of {prefix} NOT done (only IPv4 is supported)")
                continue
            scan = networkscan.Networkscan(str(prefix.prefix))
            scan.run()
            self.log_info(f'Scan of {prefix} done.')
            hosts_found = {ip: reverse_lookup(ip) for ip in scan.list_of_hosts_found}
            results.append((prefix, ipaddress.IPv4Network(str(prefix.prefix)), hosts_found))

        for prefix, network, hosts_found in results:
            self.update_prefix(prefix, network, hosts_found)

    def update_prefix(self, prefix, network, hosts_found):
        # extract address info from Netbox, keyed by bare IP so lookups don't
        # depend on the individual address having the same mask as the parent
        # prefix (which NetBox does not enforce)
        netbox_addresses = {
            str(ip.address.ip): ip
            for ip in IPAddress.objects.filter(address__net_host_contained=str(network))
        }

        # Routine to mark as DEPRECATED each Netbox entry that does not respond to ping
        for address in network.hosts(): # for each address of the prefix x.x.x.x/yy...
            ip = netbox_addresses.get(str(address))
            if ip is None or str(address) in hosts_found: # unknown to Netbox, or alive (handled below)
                continue
            if ip.status != IPAddressStatusChoices.STATUS_DEPRECATED and ip.status not in PROTECTED_STATUSES:
                if self.save_address(ip, status=IPAddressStatusChoices.STATUS_DEPRECATED):
                    self.log_failure(f"Host {ip} exists in netbox but not responding --> DEPRECATED")

        if not hosts_found:
            self.log_warning(f'No host found in network {prefix}')
        else:
            self.log_success(f'IPs found: {list(hosts_found)}')

        for address, name in hosts_found.items(): # for each ip in the ping list...
            ip = netbox_addresses.get(address)
            if ip is None: # the pinged address is NOT present in Netbox, I have to add it
                ip = IPAddress(address=f'{address}/{network.prefixlen}')
                if self.save_address(ip, status=IPAddressStatusChoices.STATUS_ACTIVE, dns_name=name):
                    self.log_success(f'Added {address} - {name}')
                continue
            # already present in Netbox: mark it as Active and check the name if it has changed.
            # Saved separately, so that a name Netbox rejects doesn't also block the status change
            if ip.status != IPAddressStatusChoices.STATUS_ACTIVE and ip.status not in PROTECTED_STATUSES:
                if self.save_address(ip, status=IPAddressStatusChoices.STATUS_ACTIVE):
                    self.log_success(f'Host {ip} is responding --> ACTIVE')
            if ip.dns_name.lower() != name.lower(): # the names in Netbox and in DNS *DO NOT* match --> update Netbox with DNS name
                if self.save_address(ip, dns_name=name):
                    self.log_success(f'Name for {address} updated to {name}')
