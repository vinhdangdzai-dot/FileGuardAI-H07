# Local font policy

Inter and JetBrains Mono were not present in the build machine's licensed local
font inventory. No font binary was downloaded or copied from an unverified source.
The UI therefore uses the offline system fallback stacks declared in
`css/tokens.css`. If font binaries are added later, include their upstream SIL Open
Font License files and verify their hashes before deployment.
