import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable, List, Union

import pandas as pd


class NamespaceConflictError(ValueError):
    """
        **Namespace conflict**:
            A domain name and a namespace (or one of its parents, e.g., *A* of *A/B*) are the same, or a namespace
            folder is a domain folder. Each name must refer to either a domain or a namespace.
    """
    pass


class CatalogManager:
    """
        **Domain catalog**:
            The catalog (*domains/catalog.xlsx*) lists the domains in *domains/* with their information (e.g., size,
            opposition and balance score). CatalogManager adds, lists and removes the domains. A domain folder and the
            catalog are changed together: if any step fails, the previous domains and catalog are kept.

            A domain can be placed into a namespace, i.e., *domains/<namespace>/domain<name>/*. A namespace can have
            several levels (e.g., *A/B* is the *B* branch of *A*). The domain names are unique in all namespaces, and
            they cannot be the same as a namespace, so a tournament can be given domain names and namespaces together.
    """
    root: Path                              #: Directory of the domains
    path: Path                              #: Path of the catalog
    lock: threading.RLock = threading.RLock()   #: Only one change on the domains at a time

    def __init__(self, root: Union[str, Path] = "domains"):
        """
            Constructor

            :param root: Directory of the domains. *Default*: *domains*
        """
        self.root = Path(root)
        self.path = self.root / "catalog.xlsx"

    @staticmethod
    def domain_name(value: Union[str, int]) -> str:
        """
            This method validates the domain name, i.e., *X* of *domains/domainX*. It must be usable as a folder name.

            :param value: Domain name as string or integer
            :return: Domain name as string
        """
        if isinstance(value, bool) or not isinstance(value, (str, int)):
            raise ValueError("Domain name must be a string or integer identifier.")

        name = str(value).strip()

        if not name or name in {".", ".."} or any(c in name for c in '/\\\0<>:"|?*'):
            raise ValueError("Domain name must be a nonempty, portable folder name.")

        return name

    @staticmethod
    def namespace_name(value: Union[None, str]) -> Union[None, str]:
        """
            This method validates the namespace, i.e., *A/B* of *domains/A/B/*. Each level must be usable as a folder
            name, and it cannot start with a dot (i.e., a hidden folder).

            :param value: Namespace whose levels are separated by "/", *None* or empty for no namespace
            :return: Namespace, or *None* for no namespace
        """
        if value is None:
            return None

        if not isinstance(value, str):
            raise ValueError("Namespace must be a string.")

        value = value.strip().strip("/")

        if not value:
            return None

        levels = [level.strip() for level in value.split("/")]

        if any(not level or level.startswith(".") or any(c in level for c in '\\\0<>:"|?*') for level in levels):
            raise ValueError("Each level of the namespace must be a nonempty, portable folder name which does not "
                             "start with a dot.")

        return "/".join(levels)

    def folder(self, name: Union[str, int], namespace: Union[None, str] = None) -> Path:
        """
            The folder of the domain

            :param name: Domain name
            :param namespace: Namespace of the domain. *Default*: No namespace
            :return: Path of the domain folder, i.e., *domains/<namespace>/domain<name>*
        """
        namespace = self.namespace_name(namespace)
        root = self.root if namespace is None else self.root.joinpath(*namespace.split("/"))

        return root / ("domain" + self.domain_name(name))

    @property
    def names(self) -> List[str]:
        """
            The names of the domains in the catalog

            :return: List of domain names
        """
        return list(self.read()["DomainName"])

    def namespace(self, name: Union[str, int]) -> Union[None, str]:
        """
            The namespace of the domain in the catalog

            :param name: Domain name
            :return: Namespace, or *None* if the domain has no namespace or it is not in the catalog
        """
        frame = self.read()
        rows = frame[frame["DomainName"] == self.domain_name(name)]

        return None if rows.empty else rows["Namespace"].iloc[0]

    def namespaces(self, frame: Union[None, pd.DataFrame] = None) -> List[str]:
        """
            This method lists the namespaces of the domains, including their parents (e.g., *A* and *A/B* for *A/B*).

            :param frame: Catalog. *Default*: The saved catalog
            :return: Sorted list of namespaces
        """
        frame = self.read() if frame is None else frame
        levels = [namespace.split("/") for namespace in frame["Namespace"].dropna()]

        return sorted({"/".join(level[:i + 1]) for level in levels for i in range(len(level))})

    def check(self, frame: pd.DataFrame):
        """
            This method checks that the domain names and the namespaces do not conflict. A domain name cannot be the
            same as a namespace or one of its parents, and a namespace folder cannot be a domain folder (e.g.,
            namespace *domainX* and domain *X*). The names are compared case-insensitively as in Windows folders.

            :param frame: Catalog to check
            :return: Nothing
        """
        namespaces = {namespace.casefold(): namespace for namespace in self.namespaces(frame)}

        for name, namespace in zip(frame["DomainName"], frame["Namespace"]):
            folder = f"{namespace}/domain{name}" if isinstance(namespace, str) else "domain" + name

            if name.casefold() in namespaces:
                raise NamespaceConflictError(f"Domain name ({name}) conflicts with namespace "
                                             f"({namespaces[name.casefold()]}).")

            if folder.casefold() in namespaces:
                raise NamespaceConflictError(f"Folder of domain ({name}) conflicts with namespace "
                                             f"({namespaces[folder.casefold()]}).")

    def read(self) -> pd.DataFrame:
        """
            This method reads the catalog. The domain names are read as string to keep the leading zeros (e.g., "01").
            The namespace of a domain without a namespace is *None*.

            :return: Catalog as DataFrame (empty if there is no catalog)
        """
        if not self.path.exists():
            return pd.DataFrame(columns=["DomainName", "Namespace"])

        frame = pd.read_excel(self.path, sheet_name="domains", dtype={"DomainName": str, "Namespace": str})
        frame = frame.loc[:, ~frame.columns.str.startswith("Unnamed")]  # Remove the index column

        if "Namespace" not in frame.columns:  # Catalogs before the namespaces
            frame.insert(1, "Namespace", None)

        frame["Namespace"] = frame["Namespace"].astype(object).where(frame["Namespace"].notna(), None)

        return frame

    def write(self, frame: pd.DataFrame, path: Union[None, str, Path] = None):
        """
            This method writes the catalog. The file is replaced only after the complete workbook is written.

            :param frame: Catalog as DataFrame
            :param path: Target path. *Default*: The catalog path
            :return: Nothing
        """
        path = self.path if path is None else Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with TemporaryDirectory(prefix=".catalog-", dir=path.parent) as temporary:
            staged = Path(temporary) / path.name

            frame.to_excel(staged, sheet_name="domains", index=False)
            staged.replace(path)

    def prune(self, folder: Path):
        """
            This method removes the given namespace folder and its parents while they are empty, i.e., the namespaces
            without any domain.

            :param folder: Namespace folder
            :return: Nothing
        """
        while folder != self.root and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
            folder = folder.parent

    def add(self, generator: Callable[..., dict], *args, namespace: Union[None, str] = None, **kwargs) -> dict:
        """
            This method generates a domain via the given generator (e.g., *generate_domain* or
            *generate_random_domain*), then saves its folder into the namespace and adds it to the catalog. The
            namespace is created if it does not exist; otherwise, the domain is added into it. A domain with the same
            name is replaced, even if it is in another namespace.

            :param generator: Domain generator which saves the domain into *output_dir* and returns its catalog row
            :param args: Arguments of the generator
            :param namespace: Namespace of the domain. *Default*: No namespace, i.e., *domains/domain<name>*
            :param kwargs: Keyword arguments of the generator
            :return: Catalog row of the domain
        """
        namespace = self.namespace_name(namespace)
        self.root.mkdir(parents=True, exist_ok=True)

        with CatalogManager.lock, TemporaryDirectory(prefix=".catalog-", dir=self.root) as temporary:
            staging = Path(temporary)

            # Generate and write the catalog into the staging directory, nothing is changed if they fail
            row = generator(*args, output_dir=staging, **kwargs)
            name = self.domain_name(row["DomainName"])
            row = {"DomainName": name, "Namespace": namespace, **row}

            frame = self.read()
            existing = frame[frame["DomainName"] == name]
            frame = frame[frame["DomainName"] != name]
            frame = pd.DataFrame([row]) if frame.empty else pd.concat([frame, pd.DataFrame([row])], ignore_index=True)

            self.check(frame)
            self.write(frame, staging / self.path.name)

            # Publish the domain folder and the catalog together; the previous domain may be in another namespace
            target, previous = self.folder(name, namespace), staging / "previous"
            current = target if existing.empty else self.folder(name, existing["Namespace"].iloc[0])

            if current.exists():
                current.replace(previous)

            published = False

            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                (staging / target.name).replace(target)
                published = True
                (staging / self.path.name).replace(self.path)
            except OSError:
                if published:  # Drop the new domain folder
                    target.replace(staging / "failed")

                if previous.exists():
                    previous.replace(current)

                self.prune(target.parent)

                raise

            self.prune(current.parent)  # The previous namespace may have no domain anymore

            return row

    def remove(self, names: List[Union[str, int]]):
        """
            This method removes the domain folders and their catalog rows. The namespaces without any domain are
            removed, too.

            :param names: Domain names
            :return: Nothing
        """
        names = list(dict.fromkeys(self.domain_name(name) for name in names))
        self.root.mkdir(parents=True, exist_ok=True)

        with CatalogManager.lock, TemporaryDirectory(prefix=".catalog-", dir=self.root) as temporary:
            frame = self.read()
            namespaces = dict(zip(frame["DomainName"], frame["Namespace"]))
            folders = {name: self.folder(name, namespaces.get(name)) for name in names}
            moved = []

            try:
                for name in names:
                    if folders[name].exists():
                        folders[name].replace(Path(temporary) / ("domain" + name))
                        moved.append(name)

                self.write(frame[~frame["DomainName"].isin(names)])
            except Exception:
                for name in moved:  # Restore the domain folders
                    (Path(temporary) / ("domain" + name)).replace(folders[name])

                raise

            for name in moved:
                self.prune(folders[name].parent)
